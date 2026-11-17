import hmac
import json
import threading
from functools import wraps
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import verify_jwt_in_request
from ..models import Message, Task, Settings
from ..services.ai import AiManager
from .. import db, socketio

bp = Blueprint('openclaw', __name__)
ai_manager = AiManager()


def require_openclaw_auth(fn):
    """要求有效的 X-OpenClaw-Token 或 JWT 登录凭证。"""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        expected = current_app.config.get('OPENCLAW_API_TOKEN') or ''
        provided = request.headers.get('X-OpenClaw-Token', '')
        if expected and provided and hmac.compare_digest(provided, expected):
            return fn(*args, **kwargs)
        try:
            verify_jwt_in_request()
        except Exception:
            return jsonify({'error': '未授权访问 OpenClaw 接口'}), 401
        return fn(*args, **kwargs)
    return wrapper


@bp.route('/message', methods=['POST'])
@require_openclaw_auth
def receive_message():
    """
    OpenClaw 推送消息到 NekoHub
    POST /api/openclaw/message
    """
    data = request.get_json(silent=True)

    if not data or not data.get('message'):
        return jsonify({'error': '缺少 message 字段'}), 400

    msg = Message(
        title=data.get('title', 'OpenClaw'),
        message=data.get('message', ''),
        priority=data.get('priority', 5),
        tags=','.join(data.get('tags', [])),
        source='openclaw'
    )
    db.session.add(msg)
    db.session.commit()

    socketio.emit('message', msg.to_dict())

    s = Settings.get_all()
    if s.get('forward_enabled') == 'true':
        from ..utils.forward import Forwarder
        mode = int(s.get('forward_mode', 0))
        if mode in (0, 1):
            threading.Thread(
                target=Forwarder.forward_all,
                args=(s, msg.title, msg.message, mode),
                daemon=True
            ).start()

    return jsonify({'success': True, 'message_id': msg.id})


@bp.route('/task/<task_id>/run', methods=['POST'])
@require_openclaw_auth
def run_task(task_id):
    """OpenClaw 触发 AI 任务"""
    task = Task.query.get(task_id)
    if not task:
        return jsonify({'error': '任务不存在'}), 404

    data = request.get_json(silent=True) or {}

    if data.get('domains'):
        task.domains = json.dumps(data['domains'])
        db.session.commit()

    threading.Thread(
        target=ai_manager.run_task,
        args=(task.to_dict(), socketio),
        daemon=True
    ).start()

    return jsonify({'status': 'running', 'task_id': task_id})


@bp.route('/task/counter/<task_id>', methods=['POST'])
@require_openclaw_auth
def increment_counter(task_id):
    """OpenClaw 增加任务计数器"""
    ai_manager.increment_counter(task_id)
    return jsonify({'success': True})


@bp.route('/status', methods=['GET'])
@require_openclaw_auth
def get_status():
    """OpenClaw 查询 NekoHub 状态"""
    return jsonify({
        'status': 'online',
        'messages_count': Message.query.count(),
        'tasks_count': Task.query.count(),
        'tasks_enabled': Task.query.filter_by(enabled=True).count()
    })
