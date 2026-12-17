"""Local h3.c smoke-test adapter. Only run with a user-installed engine and weight files."""
import argparse, os, subprocess, json
from pathlib import Path
from desk import h3_status
from producer import prompts, audit
def main():
    cp=argparse.ArgumentParser()
    cp.add_argument('plan',type=Path)
    cp.add_argument('job')
    cp.add_argument('--render-test',action='store_true',help='run a short local hardware test using your own h3.c installation')
    cp.add_argument('--first-frame',type=Path)
    args=cp.parse_args()
    p=json.loads(args.plan.read_text()); audit(p)
    j=next((j for j in prompts(p) if j['id']==args.job),None)
    if not j:cp.error('Unknown job')
    print(j['still'])
    if not args.render_test:
        print('Dry run. No inference. Local paths configured:',h3_status());return
    if not h3_status():cp.error('Set LAYAR_H3 and LAYAR_H3_WEIGHTS first. No cloud fallback.')
    dest=args.plan.resolve().parent/'local'/'h3-test.mp4'
    dest.parent.mkdir(exist_ok=True)
    if dest.exists():cp.error('Test output already exists')
    cmd=[str(Path(os.environ['LAYAR_H3']).resolve()),'-d',str(Path(os.environ['LAYAR_H3_WEIGHTS']).resolve()),
         '-p',j['setup']+' Natural movement, one gentle blink, no speech.',
         '--width','512','--height','512','--frames','22','--steps','20','--layers','50','--reuse','1','--ssd-streaming','-o',str(dest)]
    if args.first_frame:cmd+=['--first-frame',str(args.first_frame.resolve(strict=True))]
    subprocess.run(cmd,check=True)
if __name__=='__main__':main()
