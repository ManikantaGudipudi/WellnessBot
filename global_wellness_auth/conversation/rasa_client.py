"""Rasa client for communicating with Rasa server."""
import requests
from typing import List, Dict, Optional, Any
import logging

logger = logging.getLogger(__name__)


class RasaClientError(Exception):
    """Custom exception for Rasa client errors."""
    pass


class RasaClient:
    """Client for interacting with Rasa REST API."""

    def __init__(self, base_url: str = "http://localhost:5005", timeout: int = 10):
        """
        Initialize Rasa client.

        Args:
            base_url: Base URL of the Rasa server (default: http://localhost:5005)
            timeout: Request timeout in seconds (default: 10)
        """
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.webhook_url = f"{self.base_url}/webhooks/rest/webhook"

    def send_message(
        self, sender_id: str, message: str, preferred_language: str = "en", metadata: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, str]]:
        """
        Send a message to Rasa REST webhook and return bot responses.

        Args:
            sender_id: Unique identifier for the conversation session
            message: User message text
            preferred_language: User's preferred language ("en" or "hi"), defaults to "en"
            metadata: Optional metadata dictionary (will be merged with preferred_language)

        Returns:
            List of bot response dictionaries with 'text' key

        Raises:
            RasaClientError: If request fails or returns invalid response
        """
        if not message or not message.strip():
            raise RasaClientError("Message cannot be empty")

        # Ensure preferred_language is valid
        if preferred_language not in ("en", "hi"):
            preferred_language = "en"

        # Build metadata, merging provided metadata with preferred_language
        final_metadata = {"preferred_language": preferred_language}
        if metadata:
            final_metadata.update(metadata)
            # Ensure preferred_language takes precedence
            final_metadata["preferred_language"] = preferred_language

        payload = {
            "sender": sender_id,
            "message": message.strip(),
            "metadata": final_metadata
        }

        try:
            response = requests.post(
                self.webhook_url,
                json=payload,
                timeout=self.timeout,
                headers={"Content-Type": "application/json"}
            )
            response.raise_for_status()

            data = response.json()
            
            if not isinstance(data, list):
                logger.warning(f"Unexpected response format from Rasa: {data}")
                raise RasaClientError("Invalid response format from Rasa server")

            # Extract text messages from Rasa responses
            messages = []
            for item in data:
                if isinstance(item, dict):
                    # Rasa REST channel returns messages with 'text' key
                    if "text" in item:
                        messages.append({"type": "text", "text": item["text"]})
                    # Handle other message types (images, buttons, etc.)
                    elif "image" in item:
                        messages.append({"type": "image", "image": item["image"]})
                    elif "attachment" in item:
                        messages.append({
                            "type": "attachment",
                            "attachment": item["attachment"]
                        })

            return messages

        except requests.exceptions.Timeout:
            logger.error(f"Timeout connecting to Rasa server at {self.webhook_url}")
            raise RasaClientError(
                "Rasa server is not responding. Please try again later."
            )
        except requests.exceptions.ConnectionError:
            logger.error(f"Connection error to Rasa server at {self.webhook_url}")
            raise RasaClientError(
                "Cannot connect to Rasa server. Please ensure it is running."
            )
        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP error from Rasa server: {e}")
            raise RasaClientError(
                f"Rasa server returned an error: {e.response.status_code}"
            )
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error: {e}")
            raise RasaClientError(f"Error communicating with Rasa server: {str(e)}")
        except (ValueError, KeyError) as e:
            logger.error(f"Error parsing Rasa response: {e}")
            raise RasaClientError("Invalid response from Rasa server")

