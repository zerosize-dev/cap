import re,sys,subprocess
sys.path.insert(0,'.')
import gen
def assemble(out, lim=48, patch_main=True):
    subprocess.check_call(['python3','split.py','base.rls','-','t_split.rls'])
    t=open('t_split.rls').read()
    newf='# ---------------------------------------------------------------------------------------------\n'+gen.gen_numrun(lim=lim)
    t=t.replace('@@NEWF@@',newf) if '@@NEWF@@' in t else t
    return t
