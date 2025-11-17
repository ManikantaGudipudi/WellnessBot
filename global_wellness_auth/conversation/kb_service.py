"""Health Knowledge Base service for Flask application."""
from pathlib import Path
from typing import Optional, Dict, Any, List
import json
import logging

logger = logging.getLogger(__name__)


class HealthKB:
    """Health Knowledge Base helper for accessing structured health information."""

    def __init__(self, kb_path: Path):
        """
        Initialize the Health KB service.

        Args:
            kb_path: Path to the health_kb.json file
        """
        self._kb_path = Path(kb_path)
        self._data = self._load()

    def _load(self) -> Dict[str, Any]:
        """
        Load the knowledge base from JSON file.

        Returns:
            Dictionary containing the health knowledge base data
        """
        try:
            with self._kb_path.open("r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            logger.error(f"Knowledge base file not found: {self._kb_path}")
            return {}
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing knowledge base JSON: {e}")
            return {}

    def get_entry(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Get a raw entry from the knowledge base.

        Args:
            key: The symptom or ailment key (e.g., "headache", "fever")

        Returns:
            Dictionary containing the entry data, or None if not found
        """
        key = key.lower().strip()
        return self._data.get(key)

    def get_advice(
        self,
        key: str,
        language: str = "en"
    ) -> Optional[Dict[str, Any]]:
        """
        Get structured advice for a symptom or ailment in the specified language.

        Args:
            key: The symptom or ailment key (e.g., "headache", "fever")
            language: Language code ("en" for English, "hi" for Hindi)

        Returns:
            Dictionary containing:
                - category: str
                - common_causes: List[str]
                - self_care: List[str]
                - red_flags: List[str]
                - disclaimer: str
            Returns None if key not found
        """
        entry = self.get_entry(key)
        if not entry:
            return None

        result: Dict[str, Any] = {
            "category": entry.get("category"),
            "common_causes": entry.get("common_causes", []),
            "self_care": entry.get("self_care", []),
            "red_flags": entry.get("red_flags", []),
            "disclaimer": entry.get("disclaimer", "")
        }

        # If Hindi requested and available, override some fields
        if language == "hi":
            hi = entry.get("hi") or {}
            if "self_care" in hi:
                result["self_care"] = hi["self_care"]
            if "red_flags" in hi:
                result["red_flags"] = hi["red_flags"]
            if "disclaimer" in hi:
                result["disclaimer"] = hi["disclaimer"]

        return result

    def list_all_keys(self) -> List[str]:
        """
        Get a list of all keys in the knowledge base.

        Returns:
            List of symptom/ailment keys
        """
        return list(self._data.keys())

    def search(self, query: str) -> List[str]:
        """
        Search for entries matching a query (simple substring match).

        Args:
            query: Search query string

        Returns:
            List of matching keys
        """
        query = query.lower().strip()
        matches = []
        for key in self._data.keys():
            if query in key.lower():
                matches.append(key)
        return matches
    
    def save_entry(self, key: str, entry_data: Dict[str, Any]) -> bool:
        """
        Save or update an entry in the knowledge base.
        
        Args:
            key: The symptom or ailment key
            entry_data: Dictionary containing the entry data
            
        Returns:
            True if successful, False otherwise
        """
        try:
            key = key.lower().strip()
            self._data[key] = entry_data
            return self._save()
        except Exception as e:
            logger.error(f"Error saving entry '{key}': {e}")
            return False
    
    def delete_entry(self, key: str) -> bool:
        """
        Delete an entry from the knowledge base.
        
        Args:
            key: The symptom or ailment key to delete
            
        Returns:
            True if successful, False otherwise
        """
        try:
            key = key.lower().strip()
            if key in self._data:
                del self._data[key]
                return self._save()
            return False
        except Exception as e:
            logger.error(f"Error deleting entry '{key}': {e}")
            return False
    
    def _save(self) -> bool:
        """
        Save the knowledge base to JSON file.
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Create backup before saving
            backup_path = self._kb_path.with_suffix('.json.bak')
            if self._kb_path.exists():
                import shutil
                shutil.copy2(self._kb_path, backup_path)
            
            # Write with pretty formatting and UTF-8 encoding
            with self._kb_path.open("w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
            
            # Reload to ensure consistency
            self._data = self._load()
            return True
        except Exception as e:
            logger.error(f"Error saving knowledge base: {e}")
            return False

