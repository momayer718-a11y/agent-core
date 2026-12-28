"""Local allocation validation from the authorized host dispatch metadata, no messages."""
from collections import Counter
from loam.station import read
from .surface import require


def verify(root,dispatch):
    # Each item contains just the four declared launch attributes, never prompt content.
    names=[]
    models=Counter()
    plan=read(root/'frozen'/'private.json')
    sealed={entry['name']:entry['case'] for entry in
            (read(p) for p in (root/'sealed').iterdir() if p.name[0].isdigit())}
    for fields in dispatch:
        require(set(fields)=={'model','task_name','fork_turns','reasoning_effort'},'unexpected metadata')
        name=fields['task_name']
        require(name in sealed and name not in names and fields['fork_turns']=='none' and
                fields['model']==sealed[name]['model'] and fields['reasoning_effort']=='medium',
                'history, identity, assignment or effort mismatch')
        names.append(name)
        models[fields['model']]+=1
    require(names==plan['names'] and set(names)==set(sealed),'missing, extra or reordered names')
    return dict(fresh=len(names),models=dict(models),ordered=True,medium=len(names),
                individual_prompt_text_checked=False)
