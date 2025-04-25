from typing import Dict, Optional
import threading
import os
from utils.logger import setup_logger

logger = setup_logger(__name__)

class PromptCache:
    """
    Thread-safe singleton class for caching prompt templates.
    Uses double-checked locking pattern for better performance.
    """
    _instance: Optional['PromptCache'] = None
    _lock = threading.Lock()
    _cache: Dict[str, str] = {}
    _file_locks: Dict[str, threading.Lock] = {}
    _file_locks_lock = threading.Lock()

    def __new__(cls) -> 'PromptCache':
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(PromptCache, cls).__new__(cls)
        return cls._instance

    @classmethod
    def _get_file_lock(cls, prompt_file: str) -> threading.Lock:
        """
        Get or create a lock for a specific file.
        This ensures that only one thread can read a specific file at a time.
        """
        with cls._file_locks_lock:
            if prompt_file not in cls._file_locks:
                cls._file_locks[prompt_file] = threading.Lock()
            return cls._file_locks[prompt_file]

    @classmethod
    def get_prompt(cls, prompt_file: str) -> str:
        """
        Get a prompt from cache or read from file if not cached.
        Thread-safe implementation with file-level locking.
        
        Args:
            prompt_file (str): Path to the prompt file
            
        Returns:
            str: The prompt content
            
        Raises:
            FileNotFoundError: If the prompt file doesn't exist
            IOError: If there's an error reading the file
        """
        # First check if the file exists
        if not os.path.exists(prompt_file):
            raise FileNotFoundError(f"Prompt file not found: {prompt_file}")

        # Try to get from cache first (no lock needed for reading)
        if prompt_file in cls._cache:
            return cls._cache[prompt_file]

        # If not in cache, we need to read the file
        file_lock = cls._get_file_lock(prompt_file)
        
        with file_lock:
            # Double-check if another thread has loaded the file while we were waiting
            if prompt_file in cls._cache:
                return cls._cache[prompt_file]
            
            try:
                with open(prompt_file, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                
                # Update the cache with the new content
                with cls._lock:
                    cls._cache[prompt_file] = content
                
                return content
            except IOError as e:
                logger.error(f"Error reading prompt file {prompt_file}: {str(e)}")
                raise

    @classmethod
    def clear_cache(cls) -> None:
        """
        Clear the prompt cache.
        Thread-safe implementation.
        """
        with cls._lock:
            cls._cache.clear()
            logger.info("Prompt cache cleared")

    @classmethod
    def remove_from_cache(cls, prompt_file: str) -> None:
        """
        Remove a specific prompt from the cache.
        Thread-safe implementation.
        
        Args:
            prompt_file (str): Path to the prompt file to remove from cache
        """
        with cls._lock:
            if prompt_file in cls._cache:
                del cls._cache[prompt_file]
                logger.info(f"Removed {prompt_file} from prompt cache") 