import re,sys,os
sys.path.insert(0,'.')
import gen
def make(out, lim=48, patch=True, extra_proof=True):
    t=open('skeleton.rls').read()
    t=t.replace('@@NEWF@@','# ---------------------------------------------------------------------------------------------\n'+(gen.gen_numrun2(lim=lim) if os.environ.get('RUN2') else gen.gen_numrun(lim=lim)))
    t=t.replace('node $fn_12 = Func i64x1 a=12 b=0','node $fn_12 = Func i64x1 a=17 b=0')
    t=t.replace('export func cap::parse 12','export func cap::parse 17')
    t=t.replace('c_export 0 func=12','c_export 0 func=17')
    t=t.replace('proof 18 rule=func_sig target=12 lo=1','proof 18 rule=func_sig target=17 lo=1')
    t=t.replace('func_region_effect func=12 ','func_region_effect func=17 ')
    k='proof 51 rule=loop_bound target=0 lo=0 hi=1000000 witness=0\n'
    add="proof 52 rule=func_sig target=12 lo=2 hi=i64,i64 witness=i64\nproof 53 rule=func_region_effect func=12 slot=0 pre=leased post=leased\nproof 54 rule=func_region_effect func=12 slot=2 pre=owned post=owned\n"
    t=t.replace(k,k+add+gen.cd_proofs())
    # data segs after seg 2 line
    m=re.search(r'^data seg 2 hex "[0-9a-f]*"\n',t,re.M)
    t=t[:m.end()]+gen.data_text()+t[m.end():]
    if patch:
        anchor='node $p_nm_r = Call i64x1 a=11 b=$p_nm_pd c=$p_nm_ta\n'
        pat='''node $p_nr_k = LocalGet i64x1 a=5 b=0
node $p_nr_ia = CmpEq maskx1 a=$p_nr_k b=$p_k1
node $p_nr_ib = Cast i64x1 a=$p_nr_ia b=0
node $p_nr_k61 = ConstI64 i64x1 const_i64=61
node $p_nr_k32 = ConstI64 i64x1 const_i64=32
node $p_nr_ic = Shl i64x1 a=$p_nr_ib b=$p_nr_k61
node $p_nr_ta = BitOr i64x1 a=$p_nm_ta b=$p_nr_ic
node $p_nr_r = Call i64x1 a=12 b=$p_nm_pd c=$p_nr_ta
node $p_nr_neg = CmpLt maskx1 a=$p_nr_r b=$p_k0
node $p_nr_good = MaskNot maskx1 a=$p_nr_neg b=0
node $p_if_nr = If i64x1 a=$p_nr_good b=0
node $p_nr_n = ShrU i64x1 a=$p_nr_r b=$p_nr_k32
node $p_nr_np = BitAnd i64x1 a=$p_nr_r b=$p_kmask32
node $p_nr_t1 = Add i64x1 a=$p_t b=$p_nr_n
node $p_nr_st = LocalSet i64x1 a=2 b=$p_nr_t1
node $p_nr_cnt = LocalGet i64x1 a=6 b=0
node $p_nr_c1 = Add i64x1 a=$p_nr_cnt b=$p_nr_n
node $p_nr_c2 = Sub i64x1 a=$p_nr_c1 b=$p_k1
node $p_nr_sc = LocalSet i64x1 a=6 b=$p_nr_c2
node $p_nr_sp = LocalSet i64x1 a=1 b=$p_nr_np
node $p_nr_wi = ShrU i64x1 a=$p_nr_np b=$p_k3
node $p_nr_w = RegionLoad i64x1 a=0 b=$p_nr_wi
node $p_nr_a = BitAnd i64x1 a=$p_nr_np b=$p_k7
node $p_nr_s = Shl i64x1 a=$p_nr_a b=$p_k3
node $p_nr_x = ShrU i64x1 a=$p_nr_w b=$p_nr_s
node $p_nr_cc = BitAnd i64x1 a=$p_nr_x b=$p_k255
node $p_nr_s9 = LocalSet i64x1 a=9 b=$p_nr_cc
node $p_nr_br = Br i64x1 a=2 b=0
node $p_nr_end = End i64x1 a=0 b=0
'''
        assert anchor in t
        t=t.replace(anchor,pat+anchor)
    open(out,'w').write(t)
if __name__=='__main__':
    make(sys.argv[1], patch=(len(sys.argv)<3 or sys.argv[2]!='nopatch'))
