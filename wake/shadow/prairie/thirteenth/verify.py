"""Read-only checks of the thirteenth study. No external data or dependencies."""
import argparse
import hashlib
from csv import DictReader
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
DIGESTS = {
    'CHECKS.md': '49daeefc92035b9e13e72ce10dfacc698bdae811748c1bceb02a96b4c98003b7',
    'EFFECTS.md': 'ed50deb6450da7260ca582bfd21525ae85c699f91492bc557099574dc5d13595',
    'FOREST.md': 'd6bbe8a3edb19a896be0e97ec88a72b896503af2f584b0aa82cb0d12bb83c0a8',
    'PASSIVE.md': 'fbf2c49e78ddd285dc147eb2f0e2d5b791ddaffb668a9f333794523097816f30',
    'PIVOT.md': '6eae170b9038d314700a4dbf0b7f30cf30abc603c8952bb469b366e02841a6c9',
    'PLAN.md': '627f70169d2a3cd6242b8c7e714edb07cf95aa24350c2990d132b80ccb8a0642',
    'RECORDS.md': '9c28f2ed3417ac7a21593ffff7d9a2fa9248b58c889b14e8ba746be3107d6bed',
    'REPORT.md': 'b75b2c8962ed42c7acb0887b26da22cfd30143f20173297cbca24949bf1ae3cc',
    'TURNS.md': '68f7ae9218a5be4bb5d585a862f12ac02e569d6e6c9b7cde1d6af8886a07a7c8',
    'audit_bounds.py': '98e7761cdea749367cefaf957a15770aa6a412cb24de66d019eda45552b9e09c',
    'audit_panels.py': '07781313d7ab17f252a222869c7e7893ef25d569635bf1d30b1eb10f38420974',
    'audit_records.py': '58d4bc288592f47efd5bf68f33a98c99df417fe88a6092633061495930cd5210',
    'audit_trees.py': '9a303ebcdb8586193c3979f03dc30499be0e93a41d69283e4422940ed8a478d2',
    'blind.py': 'fe3ee5c844095fe404156f366031d724e8cd6015d6285f4a971b843c98f311d2',
    'bounds.csv': '39efeffe6e8d4d286fcb672dbe2d93d549ef86ba0e7757ed719cfe012b495979',
    'budget.csv': '30e1fca53984087fe056a4d0df6d7eb5d9aa142ad694d860206886e68d801b51',
    'census.py': '7e5d6f0d1e3cb024277367355b9adbddb19ff4cbd3ac66210ca95b55fb18d45f',
    'costs.csv': '3dee7ccbb2ee9bae32bce3ef6f4f4470f46b9560762dc0a329cd1b2366d260af',
    'demo.py': '26561599c8530f26667ba5ff4da7c82d961f1088b469e1abfac1535f5686c146',
    'diversity.csv': 'aa8bce81a1a0a7445a60f25b3c0d257d6836ab3ff400d9f3f1580d01159d6e3b',
    'examples.csv': '8ccf143e39144cd76ce6e28b2330b421b6cc67d59d013dcd46bc87ed0d323ce7',
    'gaps.csv': '37d269d2f5e3bde665e680360e8e38e9d8877eba175c1eaee0d6925e1c51e0f9',
    'gaps.py': 'cba96beee605740eb0654748087deaf0e507624851978b1760959341895cc546',
    'lengths.csv': 'c8778eae3096013ab2780f3b6e4f57711a5cbd729e56a197ab9c53633483930a',
    'optimal.csv': '6a1425b7e13ddde7369c0141ac0187f80ecaddc4262a6abf3416b029929601e3',
    'panel.py': '6c2fbb0ce12ec880f4a0c62ac621d304c17349e28249381b96cc34f4039071ba',
    'panels.csv': 'c2cb3442458bf7137e4ad749fb238a4057ab5922e863f668024cb9b13371c32b',
    'periodic.csv': 'cb00f7c4e4b01e1712a2176d597d824306861535adbe17672f9e2d68fe8d4659',
    'price.csv': '79717d1e4817c055173566b63184ec455d1f863e7a3bd1b6d97dce09f7cb1fd2',
    'programs.csv': '3b6da596ee22f0403e999784984eea7d31b450030ca6e43de40e1d6c3b41af14',
    'readings.csv': '5e38c2a1fefb6492a5cf6c00651c4e87229da3657a03af8f091a3901bda058af',
    'records.csv': 'a1e0cc6dc87e72204949620aedc9175cc0a3a7e15f9a69bf3ac551dbfdf51a19',
    'shortest.csv': 'bcc9d9e60fe8d66917eb8e3734f50238076ce051f52f4855404aad0e4abd0b39',
    'trees.csv': '9ff2963a1d1eb0fc75582a319e3cd7b275c9b130fbf78abe523ffb1fc6d9feb3',
    'trees.py': '79b615b6e9e6c680720a349b36a7c724b76a3561e4fa340829042a53d5b07692',
    'trials.csv': '875b825c95de87a51106757b4a919b5277b74fd9b2e4aeb7abea1f72ad0adc40',
    'turns.py': 'a300850a7c5cd5d44b93dbdeb4d3f98e8c2daa8897062005cbc1284981923cc1',
    'walks.csv': '543078b83eca291d885c3ff8d770b051171958ab6b90c0d54d1b7f386622eb9d',
    'walks.py': 'edfa91c4734ab9e4fccc87b2e193aab05a25fdfc2d77b9fcf10c9b9d1ef8a342',
}


def require(ok,message):
    if not ok:
        raise ValueError(message)


def read_data():
    data = {}
    for name,digest in DIGESTS.items():
        p = HERE/name
        require(p.is_file() and not p.is_symlink(),'missing or linked file '+name)
        raw = p.read_bytes()
        require(hashlib.sha256(raw).hexdigest()==digest,'digest mismatch '+name)
        if name.endswith('.csv'):
            data[p.stem] = raw.decode('utf-8').splitlines()
    count = sum(len(lines)-1 for lines in data.values())
    require(len(data)==18 and count==65917,'data size')
    print('File checks:',len(DIGESTS),'files,',count,'data rows.',flush=True)
    return data


def claims(data):
    def table(name):
        return list(DictReader(data[name]))
    panels = table('panels')
    sample = table('walks')
    price = table('price')
    for n,expected,sizes in [(3,(8,2,0,0),(576,576,576)),(4,(64,24,24,8),(1792,1781,1779)),
                            (5,(1024,544,480,0),(8000,7801,7785)),
                            (6,(32768,22320,20880,624),(42624,39904,39782))]:
        base = [r for r in panels if int(r['n'])==n and 'B' not in r['code']]
        def covered(test):
            return sum(int(r['labeled']) for r in base if test(r))
        result = (covered(lambda r:True),covered(lambda r:int(r['complete'])),
                  covered(lambda r:int(r['full'])),
                  covered(lambda r:int(r['portable'])>1 and r['portable_buttons']=='0'))
        require(result==expected,'orientation totals')
        counts = tuple(sum(int(r[key]) for r in sample if int(r['n'])==n)
                       for key in ('trials','all_seen','certified'))
        require(counts==sizes,'natural records')
    require(len(price)==8 and sum(int(r['effects']) for r in price)==61222
            and all(int(r['max_new'])-int(r['max_base'])==3 and r['max_extra']=='5' for r in price),
            'cost increase')
    require(all(int(r['portable'])==1 for r in panels if 'B' in r['code']),'maximal symmetry')
    require(sum(r['automorphisms']=='1' for r in sample)==58,'rigid classes')
    most = max(table('shortest'),key=lambda r:int(r['shortest'])-int(r['floor']))
    require([most[k] for k in ['j','floor','shortest','closed']]==['116','25','37','41'],
            'largest length discrepancy')
    require(int(sample[116]['certified'])==12 and int(sample[116]['best'])==70,'sample 116')


def demonstration(data):
    from demo import load_views, describe
    from blind import translate
    views = load_views(data['records'])
    times = {(72,'L'):(92,93,6),(72,'R'):(62,67,6),(143,'L'):(70,71,6),(143,'R'):(46,52,6)}
    require({key:describe(v) for key,v in views.items()}==times,'replay times')
    for r in DictReader(data['programs']):
        j = int(r['j'])
        answer,readings = translate(views[j,'L'],views[j,'R'],r['source'])
        require((answer or 'refuse')==r['answer'] and len(readings)==int(r['maps']),
                'demonstration output')


def original(data):
    import census, gaps, trees, walks, turns
    generated = {}
    for group in (census,gaps,trees,walks,turns):
        print('Original calculation:',group.__name__,flush=True)
        tables = group.experiment(generated) if group in (walks,turns) else group.experiment()
        for key,rows in tables.items():
            require(key not in generated and rows==data[key],'original rows '+key)
            generated[key] = rows
    require(generated.keys()==data.keys(),'table coverage')
    print('All original tables reproduced in row order.',flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--both',action='store_true',help='also regenerate every table in memory')
    args = parser.parse_args()
    data = read_data()
    claims(data)
    import audit_panels, audit_trees, audit_records, audit_bounds
    audit_panels.verify(data)
    audit_trees.verify(data)
    audit_records.verify(data)
    audit_bounds.verify(data)
    demonstration(data)
    if args.both:
        original(data)
    print('OK',flush=True)


if __name__=='__main__':
    main()
