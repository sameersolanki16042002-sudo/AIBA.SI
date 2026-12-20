import argparse, os, socket, secrets, threading, webbrowser
p=argparse.ArgumentParser(); p.add_argument('--lan',action='store_true'); args=p.parse_args()
if args.lan:
    os.environ['AIBA_TOKEN']=secrets.token_urlsafe(12)
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
            sock.connect(('192.0.2.1',80)); ip=sock.getsockname()[0]
    except OSError: ip='YOUR_LAPTOP_IP'
    print(f'Phone URL: http://{ip}:8765\nAccess code: {os.environ["AIBA_TOKEN"]}\nUse only on trusted private Wi-Fi. HTTP is unencrypted; do not port-forward.',flush=True)
print('Laptop: http://127.0.0.1:8765',flush=True)
threading.Timer(1.5,lambda:webbrowser.open('http://127.0.0.1:8765')).start()
import uvicorn
uvicorn.run('aiba.app:app',host='0.0.0.0' if args.lan else '127.0.0.1',port=8765,log_level='info')
