"""Observer receives only target labels and two output change bits."""
import random,json
# S sensor port, M fragment, T actuator, R resource, E board, C shared compute
ops=dict(swapC='C',lossC='C',split='C',serial='C',moveM='Ma Mb',moveT='Ta Tb',
         block='Ta Tb',dry='Ra Rb',cutA='Sa',cutB='Sb',cross='Sa Sb',
         freeze='Ea Eb',remove='Ea Eb',renew='C Sa Sb Ma Mb Ta Tb Ra Rb',
         renewFreeze='C Sa Sb Ma Mb Ta Tb Ra Rb Ea Eb')
pool=sorted(set(' '.join(ops.values()).split()))
def learn(samples):
    pred={}
    for arm in range(2):
        def forecast(nodes):
            return {op:int(bool(set(tags.split())&set(nodes)) and
                           sum(int(row[op][arm]) for row in samples)>len(samples)/2)
                    for op,tags in ops.items()}
        def cost(nodes):
            f=forecast(nodes)
            return sum(f[k]!=int(row[k][arm]) for row in samples for k in ops)
        def choose(types):
            nodes=[]
            for kind in types:
                choices=[n for n in pool if n.startswith(kind)]
                nodes.append(min(choices,key=lambda n:cost([n])))
            return nodes
        for label,types in [('sensor','S'),('resource','R'),('board','E'),('compute','C'),('memory','M'),('tool','T'),('group','CSMTR'),('world','CSMTRE')]:
            nodes=choose(types)
            pred.setdefault(label,[]).append([nodes,forecast(nodes)])
        for size in (5,6):
            for i in range(100):
                nodes=random.Random(9000+arm*1000+i).sample(pool,size)
                pred.setdefault(f'r{size}_{i}',[]).append([nodes,forecast(nodes)])
    return pred
if __name__=='__main__':
    from rig import changed,D
    train=[{k:changed(seed,k) for k in ops} for seed in range(1,5)]
    print(train)
    pred=learn(train)
    print(pred['world'])
    (D/'lock.json').write_text(json.dumps(dict(train=train,pred=pred))+'\n')
