import sys
import os
from app import create_app, socketio

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

env = os.environ.get('FLASK_ENV', 'production')
app = create_app(env)

if __name__ == '__main__':
    host = os.environ.get('HOST', '127.0.0.1')
    port = int(os.environ.get('PORT', '5000'))
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'

    print("=" * 60)
    print("🐱 NekoHub Web Server Starting...")
    print("=" * 60)
    print(f"Backend URL: http://{host}:{port}")
    print(f"Frontend URL: http://localhost:5173 (dev) or http://{host}:{port} (prod)")
    print("=" * 60)

    run_kwargs = {'host': host, 'port': port, 'debug': debug}
    if debug and host in ('127.0.0.1', 'localhost', '::1'):
        run_kwargs['allow_unsafe_werkzeug'] = True
    socketio.run(app, **run_kwargs)
