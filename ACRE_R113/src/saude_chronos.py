"""Mensagens da captura, reserva de espaço e diagnóstico local independente."""
import gzip, json, re, shutil, time, zlib
from funding import LABEL, transition
from pathlib import Path

RESERVE = 10 * 1024**3

class FeedStopped(RuntimeError):
    def __init__(self, message, *, retry=False):
        super().__init__(message)
        self.retry = retry

def disk_check(folder):
    free = shutil.disk_usage(folder).free
    if free < RESERVE:
        raise FeedStopped(f"CHRONOS disk reserve | {free/1024**3:.2f} GiB livres, mínimo de 10 GiB no volume da captura")
    return free

def classify(message):
    """Falha desconhecida, quebra de integridade ou limite do servidor não gera repetição."""
    text = message.casefold()
    if 'funding time' in text:
        return 'FUNDING', False
    if any(key in text for key in ('http status=', 'invalidstatus','http 4','429','418','403','451',
                                     'rate limit', 'policy violation', '1008', 'certificate_verify_failed')):
        return 'SERVIDOR', False
    if any(key in text for key in ('no space left','disk reserve','database or disk is full','disk quota')):
        return 'DISCO', False
    if 'clock changed' in text:
        return 'RELÓGIO', False
    if any(key in text for key in ('crossed', 'rollback', 'hash', 'mismatch','trade counters','invalid depth','invalid book','price tick','queue overflow','memory bound','queue backlog')):
        return 'INTEGRIDADE', False
    if any(key in text for key in ('missing depth updates', 'pu discontinuity', 'does not bridge snapshot','no diff bridged')):
        return 'SEQUÊNCIA', False
    if any(key in text for key in ('feed stale','mark price stale','stale websocket depth event','chronos depth reception')):
        return 'DADOS ATRASADOS', True
    if any(key in text for key in ('websocket disconnected','connectionclosederror','connectionreseterror',
           'no close frame received','ping timeout','keepalive ping','connection reset by peer',
           'timed out during opening handshake','incomplete read','connectionabortederror')):
        return 'CONEXÃO', True
    return 'CAPTURA', False

def safe_line(msg):
    text = ' '.join(str(msg).split())
    text = re.sub(r'(?i)(?:bearer\s+|nvapi-|api[_-]?key[=: ]+)\S+', '[oculto]', text)
    return ''.join(t for t in text if t.isprintable())[:1000]

def read_failure(folder):
    folder = Path(folder)
    try:
        with (folder/'failed.json').open('rb') as f:
            item = json.loads(f.read(16384))
        if isinstance(item,dict) and isinstance(item.get('error'),str) and item['error'].strip():
            return safe_line(item['error']), item.get('frames'), 'failed.json'
    except (ValueError, OSError):
        pass
    try:
        with (folder/'chronos_capture.log').open('rb') as f:
            f.seek(max(0, f.seek(0,2)-32768))
            lines = f.read().decode('utf8', errors='replace').splitlines()
        for line in reversed(lines):
            if re.match(r'^[\w.]+(?:Error|Exception|Exit|Closed|Timeout|Cancelled|Interrupt):',line) or 'ConnectionClosedError:' in line:
                return safe_line(line),None,'chronos_capture.log'
    except OSError:
        pass
    return 'Sem exceção gravada pelo produtor',None,'processo'

def failure(folder, code=None, fallback=None):
    msg, count, source = read_failure(folder)
    if source == 'processo' and fallback:
        msg = fallback
    label, retry = classify(msg)
    prefix = f'CHRONOS [{label}] {msg}'
    if type(count) is int:
        prefix += f' | quadros {count}'
    if code is not None:
        prefix += f' | sinal {-code}' if code < 0 else f' | saída {code}'
    detail = f'{prefix}\nRegistro {Path(folder)/source if source!="processo" else Path(folder)/"chronos_capture.log"}'
    return FeedStopped(detail, retry=retry and source!='processo' and (code is None or code>0))

def funding_diagnosis(folder, count):
    """Lê somente amostras locais. Um arquivo rejeitado não é prova de liquidação."""
    if type(count) is not int or not 0 <= count <= 7201:
        return ['FUNDING | índice do quadro indisponível']
    result = []
    for market, label in LABEL.items():
        path = Path(folder) / f'tape.{market}.events.jsonl.gz'
        path = next((p for p in (path.with_name(path.name + '.rejected'), path)
                     if not p.is_symlink() and p.is_file()), None)
        if path is None:
            continue
        old = None
        index = 0
        try:
            if path.stat().st_size > 512 * 1024**2:
                continue
            with gzip.open(path, 'rb') as data:
                while True:
                    line = data.readline(8 * 1024**2 + 1)
                    if not line or len(line) > 8 * 1024**2:
                        break
                    rec = json.loads(line)
                    if rec.get('market') != market or rec.get('kind') != 'sample':
                        continue
                    q = rec['event']
                    if index == count:
                        mark, due = q['mark_time'], q['next_funding']
                        if type(mark) is not int or type(due) is not int or due > mark:
                            break
                        detail = f'T − marcação = {due-mark} ms' if due else 'T zerado'
                        try:
                            transition(market, q, old, q['received'])
                            status = 'compatível com a transição prevista'
                        except ValueError:
                            status = 'fora da transição prevista'
                        result.append(f'FUNDING | {label} | índice {index} | {detail} | {status}')
                        break
                    old = q
                    index += 1
        except (ValueError, OSError, EOFError, KeyError, TypeError, AttributeError, zlib.error):
            continue
    return result or ['FUNDING | sem amostra conclusiva nos arquivos do piloto']

def diagnose(root):
    dirs = [p for p in Path(root).glob('R11*-*-piloto/CHRONOS') if p.is_dir() and not p.is_symlink()]
    if dirs:
        d=max(dirs, key=lambda x:x.stat().st_mtime_ns)
        print('Último piloto',d)
        if (d/'sealed.json').is_file() and not (d/'failed.json').exists():
            print('Captura selada. Confira os resultados do piloto.')
        else:
            print(failure(d))
            message,count,_=read_failure(d)
            if 'funding time' in message.casefold():
                for line in funding_diagnosis(d,count):
                    print(line)
    else:
        print('Nenhum piloto R113 encontrado em',root)
    print(f'Espaço livre agora {disk_check(root)/1024**3:.2f} GiB | mínimo 10 GiB')

def pilot(capture_fn,root,run,ui,atlas,dex,proc,*,sleep=time.sleep):
    for attempt in range(2):
        # Nunca continuar uma sessão que perdeu observações.
        suffix='-piloto' if not attempt else '-retry1-piloto'
        dest=root/(run+suffix)
        try:
            return capture_fn(dest,ui,atlas,dex,proc)
        except FeedStopped as exc:
            if not exc.retry or attempt or proc.poll() is not None:
                raise
            print(exc,flush=True)
            disk_check(root)
            print('Piloto interrompido preservado. Nova tentativa em 5 s, desde o início, sem NVIDIA.',flush=True)
            sleep(5)
            if proc.poll() is not None:raise RuntimeError('Fork encerrado, nova tentativa cancelada') from exc

def probe(root,run):
    """90 s de dados públicos, sem motor de pesquisa, fork, credenciais ou decisões."""
    from r111_chronos import Session, verify_public_origin
    disk_check(root)
    dest=root/(run+'-captura')/'CHRONOS'
    dest.mkdir(parents=True,exist_ok=False,mode=0o700)
    print('Diagnóstico público de 90 s',dest,flush=True)
    session=Session(dest)
    try:
        start=time.monotonic()
        next_message=0
        while True:
            n=session.refresh()
            elapsed=time.monotonic()-start
            if elapsed>=next_message:
                print(f'{elapsed:.0f} s | {n} quadros alinhados de Spot, USD-M e COIN-M',flush=True)
                next_message+=15
            if elapsed>=90:break
            time.sleep(.25)
        print('Conferindo a gravação e os eventos...',flush=True)
        tape=session.finish()
        verify_public_origin(tape)
        if not session.audit['passed'] or session.audit['frames']<90:
            raise FeedStopped('CHRONOS coleta parcial, sem validação')
        print('Funding | quadros com pausa',session.audit['funding_paused_frames'])
        print('R113_CAPTURA_OK',session.audit['frames'],'quadros',session.audit['raw_events'],'eventos')
    finally:
        if not session.closed:session.abort()
        elif session.reader is not None:session.reader.close()
