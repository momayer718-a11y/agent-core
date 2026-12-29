"""Finite diary for the two-axis swap in the final example.
Both chutes receive a parcel on all 23 days, with straight mounts.
"""
from separate import BASE,advance,held,number,pulse,stringify


def diary():
    rows = []
    for k in (6,9,12):
        actual_records = []
        for m in (0,1):
            local = remote = clamped = BASE
            T = U = appeared = 0
            visible = []
            for day in range(1,24):
                cam = -1 if T else 1
                own = -1 if T and day>T+7 else 1
                outside = -1 if U and day>U+7 else 1
                left = pulse(3,m,own,outside)
                opposite = pulse(3,m,1,outside)
                local,got = advance(local,cam,left,3,k,1)
                clamped,alt = advance(clamped,1,opposite,3,k,1)
                remote,_ = advance(remote,-1 if U else 1,(1,1),3,9,1)
                if not T and local[3]==k:
                    T = day
                if not U and remote[3]==9:
                    U = day
                changed = sum(1<<i for i in (0,1) if left[i]!=opposite[i])
                if changed and not appeared:
                    appeared = day
                assert not changed or changed==1<<m
                seen = (day,cam,*left,got,local[3],number(local[0]),number(local[1]),
                        stringify(z[2] for z in local[:2]),local[2],held(local))
                visible.append(seen)
                rows.append((k,m,*seen,*opposite,alt,changed))
            assert T==k-1 and U==8 and appeared==T+8
            assert held(local)=={6:m,9:0,12:1-m}[k]
            assert all(number(z)==3 for z in local[:2])
            actual_records.append(visible)
        assert (actual_records[0]==actual_records[1])==(k==9)
    header = ('K,drive,day,cam,arrival_A,arrival_B,caught,weight,A,B,scars,slider,active,'
              'clamp_A,clamp_B,clamp_caught,changed')
    return header+'\n'+''.join(','.join(map(str,s))+'\n' for s in rows)
