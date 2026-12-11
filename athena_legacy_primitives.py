import hashlib, json, struct, time

CONFIG = '''[NEAT]
fitness_criterion = max
fitness_threshold = 1.0
pop_size = {population}
reset_on_extinction = False
no_fitness_termination = True
seed = {seed}
[DefaultGenome]
activation_default = tanh
activation_mutate_rate = 0.1
activation_options = tanh sin gauss
aggregation_default = sum
aggregation_mutate_rate = 0.0
aggregation_options = sum
bias_init_mean = 0.0
bias_init_stdev = 1.0
bias_max_value = 30.0
bias_min_value = -30.0
bias_mutate_power = 0.5
bias_mutate_rate = 0.7
bias_replace_rate = 0.1
bias_init_type = gaussian
compatibility_disjoint_coefficient = 1.0
compatibility_weight_coefficient = 0.5
conn_add_prob = 0.5
conn_delete_prob = 0.5
enabled_default = True
enabled_mutate_rate = 0.01
enabled_rate_to_true_add = 0.0
enabled_rate_to_false_add = 0.0
feed_forward = True
initial_connection = full_direct
node_add_prob = 0.2
node_delete_prob = 0.2
num_hidden = 0
num_inputs = 3
num_outputs = 1
response_init_mean = 1.0
response_init_stdev = 0.0
response_max_value = 30.0
response_min_value = -30.0
response_mutate_power = 0.0
response_mutate_rate = 0.0
response_replace_rate = 0.0
response_init_type = gaussian
weight_init_mean = 0.0
weight_init_stdev = 1.0
weight_max_value = 30.0
weight_min_value = -30.0
weight_mutate_power = 0.5
weight_mutate_rate = 0.8
weight_replace_rate = 0.1
weight_init_type = gaussian
single_structural_mutation = false
structural_mutation_surer = default
[DefaultSpeciesSet]
compatibility_threshold = 3.0
[DefaultStagnation]
species_fitness_func = max
max_stagnation = 15
species_elitism = 2
[DefaultReproduction]
elitism = 2
survival_threshold = 0.2
min_species_size = 2
'''

def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()

def sha(data): return hashlib.sha256(data).hexdigest()

def proof(record, prev):
    # Proof is limited to the two selected images and the descriptive checkpoint.
    payload={'record':record,'prev':prev,'bits':12}
    start=time.perf_counter(); prefix=b'ACRE-ST-030:art-only:v1\0'+canonical(payload)
    for nonce in range(1_000_000):
        h=hashlib.sha256(prefix+struct.pack('>Q',nonce)).hexdigest()
        if h.startswith('000'):
            return dict(payload,nonce=nonce,hash=h,attempts=nonce+1,pow_s=time.perf_counter()-start)
    raise RuntimeError('limite PoW atingido')

def verify_proof(b):
    payload={k:b[k] for k in ('record','prev','bits')}
    h=sha(b'ACRE-ST-030:art-only:v1\0'+canonical(payload)+struct.pack('>Q',b['nonce']))
    return b['bits']==12 and b['attempts']==b['nonce']+1 and h==b['hash'] and h.startswith('000')
