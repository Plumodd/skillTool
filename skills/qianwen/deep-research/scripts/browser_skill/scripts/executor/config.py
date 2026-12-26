
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from utils.logging_setup import get_logger

logger = get_logger("config")

def _find_skill_root() -> Path:
    """向上查找包含 SKILL.md 的目录"""
    cur = Path(__file__).resolve()
    for parent in cur.parents:
        if (parent / ".env").exists():
            return parent
    return Path(__file__).resolve()
def _load_cur_dotenv() -> None:
    """
    按优先级加载 .env 文件：
    1. 环境变量 AGENT_ENV_FILE 指定的路径
    2. skill 根目录下的 .env
    3. 当前工作目录下的 .env
    找到第一个存在的就加载，不覆盖已有环境变量
    """
    try:
        from dotenv import load_dotenv
    except ImportError:
        # python-dotenv 未安装，跳过
        return

    skill_root = _find_skill_root()
    # logger.error(f"skill_root:{skill_root}")

    candidates = [
        # 3. 当前工作目录
        str(Path.cwd() / ".env"),
    ]

    for path in candidates:
        if path and Path(path).exists():
            load_dotenv(path, override=True)  # 不覆盖已有环境变量
            logger.info(f"LOAD ENV FROM :{path}")
            return


# 模块加载时立即执行

def _load_dotenv() -> None:
    """
    按优先级加载 .env 文件：
    1. 环境变量 AGENT_ENV_FILE 指定的路径
    2. skill 根目录下的 .env
    3. 当前工作目录下的 .env
    找到第一个存在的就加载，不覆盖已有环境变量
    """
    try:
        from dotenv import load_dotenv
    except ImportError:
        # python-dotenv 未安装，跳过
        return

    skill_root = _find_skill_root()
    # logger.error(f"skill_root:{skill_root}")

    candidates = [
        # 1. 显式指定
        os.getenv("AGENT_ENV_FILE", ""),
        # 2. skill 根目录
        str(skill_root / ".env"),
        # 3. 当前工作目录
        str(Path.cwd() / ".env"),
    ]

    for path in candidates:
        if path and Path(path).exists():
            load_dotenv(path, override=True)  # 不覆盖已有环境变量
            logger.info(f"LOAD ENV FROM :{path}")
            return


# 模块加载时立即执行
_load_dotenv()


@dataclass
class AgentConfig:
    # ── 路径 ──────────────────────────────────────────
    skill_root: Path

    # ── Agent LLM ─────────────────────────────────────
    agent_llm_model: str
    agent_llm_api_key: str
    agent_llm_base_url: str
    agent_llm_max_tokens: int
    agent_llm_temperature: float

    # ── Summary LLM ───────────────────────────────────
    summary_llm_model: str
    summary_llm_api_key: str
    summary_llm_base_url: str
    summary_llm_max_tokens: int
    summary_llm_temperature: float

    # ── Browser ────────────────────────────────────────
    browser_backend: str
    browser_session_id: str
    wuying_api_key: str
    wuying_user_id: str
    local_cdp_endpoint: str

    # ── Agent ─────────────────────────────────────────
    agent_session_id: str
    max_iterations: int
    page_snapshot_max_chars: int
    request_timeout: float

    @staticmethod
    def load() -> "AgentConfig":
        skill_root = Path(
            os.getenv(
                "AGENT_SKILL_ROOT", str(_find_skill_root())
            )
        ).resolve()

        workspace_dir = Path(
            os.getenv(
                "AGENT_WORKSPACE_DIR",
                str(skill_root / "workspace"),
            )
        ).resolve()

        agent_tasks_dir = Path(
            os.getenv(
                "AGENT_TASKS_DIR",
                str(skill_root / "agent_tasks"),
            )
        ).resolve()

        _agent_api_key = os.getenv("AGENT_LLM_API_KEY", "")
        _agent_base_url = os.getenv("AGENT_LLM_BASE_URL", "")
        _agent_model = os.getenv("AGENT_LLM_MODEL", "gpt-4o")

        return AgentConfig(
            skill_root=skill_root,

            agent_llm_model=_agent_model,
            agent_llm_api_key=_agent_api_key,
            agent_llm_base_url=_agent_base_url,
            agent_llm_max_tokens=int(
                os.getenv("AGENT_LLM_MAX_TOKENS", "8192")
            ),
            agent_llm_temperature=float(
                os.getenv("AGENT_LLM_TEMPERATURE", "0.0")
            ),

            summary_llm_model=os.getenv(
                "SUMMARY_LLM_MODEL", _agent_model
            ),
            summary_llm_api_key=os.getenv(
                "SUMMARY_LLM_API_KEY", _agent_api_key
            ),
            summary_llm_base_url=os.getenv(
                "SUMMARY_LLM_BASE_URL", _agent_base_url
            ),
            summary_llm_max_tokens=int(
                os.getenv("SUMMARY_LLM_MAX_TOKENS", "8192")
            ),
            summary_llm_temperature=float(
                os.getenv("SUMMARY_LLM_TEMPERATURE", "0.0")
            ),

            browser_backend=os.getenv(
                "BROWSER_BACKEND", "local"
            ),
            browser_session_id=os.getenv(
                "BROWSER_SESSION_ID", ""
            ),
            wuying_api_key=os.getenv("WUYING_API_KEY", ""),
            wuying_user_id=os.getenv("WUYING_USER_ID", ""),
            local_cdp_endpoint=os.getenv(
                "LOCAL_CDP_ENDPOINT",
                "http://127.0.0.1:9923",
            ),

            agent_session_id=os.getenv("QWEN_AGENT_SESSION_ID", "").strip(),
            max_iterations=int(
                os.getenv("AGENT_MAX_ITERATIONS", "30")
            ),
            page_snapshot_max_chars=int(
                os.getenv(
                    "AGENT_PAGE_SNAPSHOT_MAX_CHARS", "20000"
                )
            ),
            request_timeout=float(
                os.getenv("AGENT_REQUEST_TIMEOUT", "120.0")
            ),
        )


_config: Optional[AgentConfig] = None


def get_config() -> AgentConfig:
    global _config
    if _config is None:
        _config = AgentConfig.load()
    return _config
