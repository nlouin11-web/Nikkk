import subprocess,numpy as np,json
from pocketsphinx import Decoder
from multiprocessing import Pool
x=np.frombuffer(subprocess.run("ffmpeg -loglevel error -i cat_day_storytime.mp4 -vn -ac 1 -ar 16000 -f s16le -".split(),capture_output=True).stdout,np.int16)
def f(l):
    d=Decoder(samprate=16000,loglevel="FATAL");d.start_utt();d.process_raw(x[int((l['start']-.1)*16000):int((l['end']+.1)*16000)].tobytes(),full_utt=True);d.end_utt();return l['text']+"  ->  "+(d.hyp().hypstr if d.hyp() else "")
if __name__=="__main__": print("\n".join(Pool(2).map(f,json.load(open('narration.json'))['lines'])))
