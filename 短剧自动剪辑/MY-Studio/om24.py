"""Experimental OpenMontage bridge for 24fps picture-only edits + a separate complete mix.
Tested only with the pinned FFmpeg compose path. Every source must be CFR 24.
Always use a new, dedicated, simple work directory and trusted local input paths.
"""
from pathlib import Path
from tools.video.video_compose import VideoCompose

class Picture24(VideoCompose):
    def _compose(self, inputs):
        if not inputs.get("audio_path") or not Path(inputs["audio_path"]).is_file():
            raise ValueError("Picture24 needs a complete external soundtrack, including speech.")
        if inputs.get("profile"):
            raise ValueError("No output-profile frame rate overrides allowed.")
        cuts=inputs["edit_decisions"]["cuts"]
        for c in cuts:
            if c.get("speed",1)!=1 or not 0<=c["in_seconds"]<c["out_seconds"]:
                raise ValueError("Only straight cuts with nonnegative source time are supported.")
            if any(abs(round(c[k]*24)-c[k]*24)>0.00001 for k in ["in_seconds","out_seconds"]):
                raise ValueError("Use source times on the 24fps grid.")
        if inputs.get("subtitle_path") and (not Path(inputs["subtitle_path"]).is_file()
            or not Path("fonts/Heavy.otf").is_file()):
            raise ValueError("Missing subtitles or local fonts/Heavy.otf")
        self._output_frames=sum(round((c['out_seconds']-c['in_seconds'])*24) for c in cuts)
        return super()._compose(inputs)

    def run_command(self, cmd, **options):
        cmd=list(cmd)
        if cmd[0]=='ffmpeg' and Path(cmd[-1]).name.startswith('seg_'):
            if '-filter:v' not in cmd or '-ss' not in cmd or '-t' not in cmd:
                raise RuntimeError("Unexpected OpenMontage segment command")
            f=cmd[cmd.index('-filter:v')+1].split(',')
            if f[-1]!='fps=30':
                raise RuntimeError('OpenMontage layout changed. Check version.')
            start=round(24*float(cmd[cmd.index('-ss')+1]))
            end=start+round(24*float(cmd[cmd.index('-t')+1]))
            # Count decoded frames, never use AAC lengths to decide where cuts go.
            vf=[f'trim=start_frame={start}:end_frame={end}','setpts=PTS-STARTPTS']+f[:-1]
            cmd=['ffmpeg','-y','-i',cmd[cmd.index('-i')+1],'-an','-vf',','.join(vf),
                 '-r','24','-pix_fmt','yuv420p','-c:v',cmd[cmd.index('-c:v')+1],
                 '-preset',cmd[cmd.index('-preset')+1],'-crf',cmd[cmd.index('-crf')+1],cmd[-1]]
        elif cmd[0]=='ffmpeg' and '-vf' in cmd:
            k=cmd.index('-vf')+1
            if cmd[k].startswith('subtitles='):
                cmd[k]=cmd[k].replace(':force_style=',':fontsdir=fonts:force_style=')
        if cmd[0]=='ffmpeg' and '-shortest' in cmd and '1:a' in cmd:
            # MP4 concat uses rounded segment durations. Restore timestamps before mux.
            cmd.remove('-shortest')
            if '-vf' in cmd:
                k=cmd.index('-vf')+1
                cmd[k]='setpts=N/(24*TB),'+cmd[k]
            else:
                k=cmd.index('-c:v')
                if cmd[k+1]!='copy':
                    raise RuntimeError('Unexpected OpenMontage mux settings')
                cmd[k:k+2]=['-vf','setpts=N/(24*TB)','-c:v','libx264','-crf','16']
            cmd[-1:-1]=['-r','24','-vsync','1','-t',str(self._output_frames/24),'-b:a','192k']
        result=super().run_command(cmd,**options)
        if '-vf' in cmd and 'fontsdir=fonts' in cmd[cmd.index('-vf')+1]:
            log=result.stderr or ''
            if isinstance(log,bytes):
                log=log.decode(errors='replace')
            Path('font-check.txt').write_text('\n'.join(l for l in log.splitlines() if 'fontselect' in l or 'Glyph ' in l))
        return result
