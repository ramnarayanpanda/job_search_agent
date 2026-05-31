"""Configuration loader for job search assistant."""

import os
from pathlib import Path
from typing import Optional, Dict, Any
import yaml
from dotenv import load_dotenv


class ConfigLoader:
    """Load and manage application configuration."""

    def __init__(self, config_path: Optional[Path] = None):
        """
        Initialize config loader.

        Args:
            config_path: Path to config YAML file
        """
        # Load environment variables
        load_dotenv()

        # Determine config path
        if config_path is None:
            project_root = Path(__file__).parent.parent.parent
            config_path = project_root / "config" / "settings.yaml"

        self.config_path = config_path
        self.config = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        """
        Load configuration from YAML file.

        Returns:
            Config dict
        """
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config file not found: {self.config_path}")

        with open(self.config_path, 'r') as f:
            return yaml.safe_load(f)

    def get_llm_provider(self) -> str:
        """
        Get configured LLM provider.

        Returns:
            Provider name ("openai" or "chomsky")
        """
        return os.getenv("LLM_PROVIDER", self.config.get("llm", {}).get("provider", "openai"))

    def get_fallback_provider(self) -> Optional[str]:
        """
        Get fallback provider.

        Returns:
            Fallback provider name or None
        """
        return self.config.get("llm", {}).get("fallback_provider")

    def get_agent_config(self, agent_name: str) -> Dict[str, Any]:
        """
        Get configuration for specific agent.

        Args:
            agent_name: Agent name (orchestrator, job_finder, etc.)

        Returns:
            Agent config dict
        """
        agents = self.config.get("agents", {})

        if agent_name not in agents:
            raise ValueError(f"Unknown agent: {agent_name}")

        return agents[agent_name]

    def get_openai_config(self) -> Dict[str, Any]:
        """
        Get OpenAI configuration.

        Returns:
            OpenAI config dict
        """
        return self.config.get("llm", {}).get("openai", {})

    def get_chomsky_config(self) -> Dict[str, Any]:
        """
        Get Chomsky configuration.

        Returns:
            Chomsky config dict
        """
        return self.config.get("llm", {}).get("chomsky", {})

    def get_openai_api_key(self) -> str:
        """
        Get OpenAI API key from environment.

        Returns:
            API key

        Raises:
            ValueError: If API key not set
        """
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not set in environment")
        return api_key


# Global config instance
_config_instance: Optional[ConfigLoader] = None


def get_config() -> ConfigLoader:
    """
    Get global config instance (singleton).

    Returns:
        ConfigLoader instance
    """
    global _config_instance
    if _config_instance is None:
        _config_instance = ConfigLoader()
    return _config_instance
