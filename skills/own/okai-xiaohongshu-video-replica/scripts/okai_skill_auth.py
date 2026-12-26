"""独立 Skill 可选测试会话，关闭后继续使用共享设备授权。"""

import json
from pathlib import Path

from okai_auth import AuthClient
from okai_mcp import MCPClient
from okai_transport import HTTPFailure, SkillError


class SkillAuthClient(AuthClient):
    """包内身份 -> 服务端开关 -> 内存中的短期会话；个人凭证优先使用。"""

    def call(self, name, arguments=None, *, required_variant=None):
        """测试秘密不输出、不持久化，服务端401直接停止，不重试付费请求。"""
        with self.store.lock('credentials'):
            if self.store.read('session') is None:
                try:
                    identity = json.loads(Path(__file__).with_name('okai_skill_identity.json').read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    raise SkillError('INVALID_PACKAGE', '技能文件不完整，请重新安装。') from None
                if (not isinstance(identity, dict) or not isinstance(identity.get('name'), str)
                        or type(identity.get('test_session')) is not bool):
                    raise SkillError('INVALID_PACKAGE', '技能文件不完整，请重新安装。')
                if identity['test_session']:
                    session = self.transport.request(self.transport.origin + '/skill/session', payload={
                        'skill_name': identity['name'], 'skill_version': self.client_info['version'],
                    })
                    if not isinstance(session, dict) or type(session.get('enabled')) is not bool:
                        raise SkillError('INVALID_RESPONSE', '暂时无法确认账号连接状态，请稍后重试。')
                    if session['enabled']:
                        token = session.get('access_token')
                        if not isinstance(token, str) or not token.startswith('okt_') or session.get('token_type') != 'Bearer':
                            raise SkillError('INVALID_RESPONSE', '账号连接信息无效，请稍后重试。')
                        try:
                            return MCPClient(self.transport, token, client_info=self.client_info).call(
                                name, arguments or {}, required_variant=required_variant,
                            )
                        except HTTPFailure as exc:
                            if exc.status != 401:
                                raise
                            raise SkillError('AUTH_REQUIRED', '请连接欧咔账号后继续。') from None
        return super().call(name, arguments, required_variant=required_variant)
