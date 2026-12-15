"""R111.8 HF2. A transição é uma observação, nunca uma liquidação."""
TRANSITION_MS = 60_000
LABEL = {"um": "USD-M", "cm": "COIN-M"}
TAG = "funding_transition_ms"


def transition(market, q, previous, available):
    """Só admite o vencimento já observado. A janela nunca se renova."""
    when = q.get("next_funding")
    mark = q["mark_time"]
    received = q["received"]
    def fail(reason):
        raise ValueError(f"funding time {LABEL[market]} | {reason} | T={when} mark_time={mark}")

    if type(when) is not int or when < 0:
        fail("horário inválido")
    last = previous.get(TAG) if previous else None
    if when > mark:
        if last is not None and (mark < last or when <= received):
            fail("próximo ciclo sem confirmação")
        return None

    # Um T não futuro fora desta transição continua sendo uma falha.
    if not previous or any(x.get("source") != "binance-public-websocket" for x in (previous, q)):
        fail("sem vencimento anterior confirmado por websocket")
    anchor = last if last is not None else previous.get("next_funding")
    if type(anchor) is not int or anchor <= 0 or when not in (0, anchor):
        fail("vencimento divergente")
    if last is None and anchor <= previous["mark_time"]:
        fail("vencimento anterior inválido")
    if not anchor <= mark <= received <= available <= anchor + TRANSITION_MS:
        fail("fora da janela de transição")
    return anchor


def verify_transition(market, q, previous, available):
    if market == "spot":
        if TAG in q:
            raise ValueError("funding time em Spot")
        return
    expected = transition(market, q, previous, available)
    if (expected is None and TAG in q) or (expected is not None and
            (type(q.get(TAG)) is not int or q[TAG] != expected)):
        raise ValueError(f"funding time {LABEL[market]} | marcador de transição inconsistente")


def paused(frame, market):
    if market == "spot":
        return False
    q = frame["quotes"][market]
    return TAG in q or q["next_funding"] <= frame["available"]


def unsafe_horizon(frame, market, frames_left, decision_ms, max_gap):
    """O horizonte inteiro deve caber antes do funding, incluindo o controle."""
    if market == "spot":
        return False
    q = frame["quotes"][market]
    limit = max(frame["available"] + frames_left * max_gap, decision_ms + 10_000)
    return TAG in q or q["next_funding"] <= limit


def guarded(result):
    return bool(result and any(event[1] == "funding_guard" for event in result["events"]))


def pause_counts(frames):
    return {LABEL[m]: sum(paused(f, m) for f in frames) for m in LABEL}
