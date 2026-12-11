"""Local proofs of acquisition order, nominal checkout and ordinary load."""
from math import ceil
import random
from time import perf_counter_ns
import tracemalloc

from .catalogue.service import read_pass,read_shelf
from .clusters.service import size_report


def source(size):
    return {'id':'rack','tool':'probe-a','pieces':[{'id':f'edge-{i}','stage':f'stage-{i%3}',
                                                 'order':i,'cells':[i%254+1,200]} for i in range(size)]}


def model(size):
    return {'id':'one','model':'classifier-k','assignments':[{'piece':f'edge-{i}','group':f'group-{i%7}'}
                                                              for i in range(size) if i%11]}


def demo(console):
    console.register(source(5))
    console.perform('rack','pass',payload=model(5))
    raw={'id':'blue-reel','operator':'photographer','stock':{'capacity':16,'leader':2,'trailer':2},
         'pieces':[f'edge-{i}' for i in range(5)]}
    reel=console.perform('rack','print',payload=raw)
    console.perform('rack','mount',payload={'id':'first-slot','reel':reel['reel'],'station':'microscope',
        'orientation':1,'trim_front':0,'trim_back':0,'reel_digest':reel['digest']})
    ticket=console.perform('rack','claim','first-slot',{'id':'first-read','purpose':'seam','recipient':'lab',
                                                      'select':['edge-0','edge-1']})
    ack=console.perform('rack','ack','first-read',{'recipient':'lab','desk':'review','digest':ticket['digest']})
    return {'summary':console.perform('rack','summary','one'),'receipt':ticket,'ack':ack,
            'inventory':console.perform('rack','state')}


def benchmark(rows):
    if not 1<=rows<=400000:
        raise ValueError('rows outside benchmark bounds')
    durations=[]
    samples=0
    tracemalloc.start()
    start=perf_counter_ns()
    try:
        for offset in range(0,rows,600):
            n=min(600,rows-offset)
            shelf=read_shelf(source(n))
            given=model(n)
            tick=perf_counter_ns()
            samples+=size_report(shelf,read_pass(given,shelf))['coverage']
            durations.append(perf_counter_ns()-tick)
        elapsed=perf_counter_ns()-start
        _,peak=tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    durations.sort()
    return {'rows':rows,'matched':samples,'items_per_second':rows*1e9/elapsed,
            'p95_ms':durations[ceil(.95*len(durations))-1]/1e6,'peak_bytes':peak}


def fuzz(seed,trials):
    if not 1<=trials<=10000:
        raise ValueError('trials outside bounds')
    generator=random.Random(seed)
    for i in range(trials):
        n=generator.randrange(1,75)
        samples=source(n)
        assignments=model(n)
        shelf=read_shelf(samples)
        expected=size_report(shelf,read_pass(assignments,shelf))
        generator.shuffle(samples['pieces'])
        generator.shuffle(assignments['assignments'])
        for row in assignments['assignments']:
            row['group']='u-'+row['group']
        observed=read_shelf(samples)
        received=size_report(observed,read_pass(assignments,observed))
        if received!=expected or observed!=shelf:
            raise RuntimeError(f'shelf replay mismatch at {seed}/{i}')
    return {'seed':seed,'trials':trials,'checks':['reorder','rename'],'mismatches':0}
