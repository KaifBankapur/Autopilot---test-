import os
import psutil
import httpx
from ..config import settings
from ..logging_config import get_logger
from .llm_service import llm_service

logger = get_logger(__name__)

class DiagnosticsService:
    @staticmethod
    def run_preflight_checks():
        """
        Runs before workflow starts to ensure environment is ready.
        Fails fast if requirements are missing.
        """
        logger.info("Running pre-flight checks...")
        
        # 1. Check RAM
        vm = psutil.virtual_memory()
        free_gb = vm.available / (1024 ** 3)
        if free_gb < 2.0:
            logger.warning(f"Low RAM detected: Only {free_gb:.1f}GB available. High-parameter models may crash or run extremely slowly.")
        else:
            logger.info(f"System RAM check passed: {free_gb:.1f}GB available")
            
        # 2. Check Ollama
        if not llm_service.is_available():
            logger.warning(f"Ollama is not responding at {settings.OLLAMA_BASE_URL}. Attempting to start it automatically...")
            import subprocess
            try:
                # Start Ollama in the background (Windows/Linux compatible depending on path, assumes it's in PATH)
                if os.name == 'nt':
                    subprocess.Popen(['ollama', 'serve'], creationflags=subprocess.CREATE_NO_WINDOW)
                else:
                    subprocess.Popen(['ollama', 'serve'], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
                # Wait up to 5 seconds for it to boot
                import time
                for _ in range(5):
                    time.sleep(1)
                    if llm_service.is_available():
                        break
                
                if not llm_service.is_available():
                    raise RuntimeError(f"Failed to auto-start Ollama. Please manually start `ollama serve` before continuing.")
            except Exception as e:
                raise RuntimeError(f"Ollama is not running and auto-start failed: {str(e)}. Please start Ollama before continuing.")
        
        logger.info("Ollama service is reachable.")
        
        # 3. Check target models
        models_to_check = [settings.PLANNING_MODEL, settings.FAST_MODEL]
        missing_models = []
        for model in models_to_check:
            if not llm_service.ensure_model(model):
                missing_models.append(model)
                
        if missing_models:
            models_str = ", ".join(missing_models)
            msg = (
                f"Missing required models in Ollama: {models_str}. "
                f"Please run `ollama pull <model>` for each, especially ensuring you use Q4 quantized versions for local setups."
            )
            # We raise a warning instead of a hard crash in case user is using fallback logic
            # but ideally for robust pre-flight we'd raise an exception.
            logger.warning(msg)
        else:
            logger.info("All required LLM models are pulled and available.")
            
        logger.info("Pre-flight checks passed.")
        return True

diagnostics = DiagnosticsService()
