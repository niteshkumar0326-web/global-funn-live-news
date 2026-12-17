import os,time,subprocess,datetime
D=os.environ.get('DATA_DIR','/data')
RTMP=os.environ.get('RTMP_URL','rtmp://a.rtmp.youtube.com/live2')
def log(*a):print(datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC'),*a,flush=True)
def main():
    pl=os.path.join(D,'playlist.txt')
    with open(pl,'w')as f:f.write("ffconcat version 1.0\nfile 'current.mp4'\nfile 'playlist.txt'\n")
    fails=0
    while True:
        k=os.environ.get('YT_STREAM_KEY','').strip()
        if not k:log('YT_STREAM_KEY not set yet; waiting');time.sleep(60);continue
        if not os.path.exists(os.path.join(D,'current.mp4')):log('no bulletin yet; waiting');time.sleep(30);continue
        log('streaming to YouTube');t=time.time()
        r=subprocess.run(['ffmpeg','-loglevel','warning','-re','-f','concat','-safe','0','-i',pl,'-c','copy','-f','flv',RTMP+'/'+k])
        fails=0 if time.time()-t>300 else fails+1
        w=min(300,10*2**min(fails,5));log('ffmpeg exited',r.returncode,'- restarting in',w,'s');time.sleep(w)
if __name__=='__main__':main()
