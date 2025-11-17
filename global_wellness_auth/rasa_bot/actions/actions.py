"""Custom actions for Rasa bot."""
from typing import Any, Text, Dict, List, Optional
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet
import logging
import os
import sys
import re

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from rasa_bot.actions.kb_service import HealthKB

logger = logging.getLogger(__name__)

# Initialize KB service
try:
    kb = HealthKB()
except Exception as e:
    logger.error(f"Failed to initialize HealthKB: {e}")
    kb = None


def normalize_symptom(raw: Optional[str]) -> Optional[str]:
    """
    Normalize a raw symptom string to a canonical KB key.
    
    This function maps natural language symptom descriptions (e.g., "my head hurts")
    to canonical knowledge base keys (e.g., "headache").
    
    Args:
        raw: Raw symptom text from user input or slot
        
    Returns:
        Canonical symptom key for KB lookup, or None if no match found
    """
    if not raw:
        return None
    
    text = raw.lower().strip()
    
    # Remove extra punctuation but preserve Unicode characters (Hindi, etc.)
    # Use re.UNICODE flag to ensure \w matches Unicode word characters
    text = re.sub(r"[^\w\s]", "", text, flags=re.UNICODE)
    
    # Simple mapping / heuristics
    # Maps common phrases to canonical KB keys
    mappings = {
        "headache": [
            "headache", "head hurts", "my head hurts", "head is hurting",
            "pain in my head", "throbbing head", "my head is throbbing",
            "head ache", "head pain", "pain in head",
            # Hindi
            "सिरदर्द", "सिर में दर्द", "माथे में दर्द"
        ],
        "fever": [
            "fever", "high temperature", "running a temperature",
            "feeling feverish", "body feels hot", "running a fever",
            "elevated temperature",
            # Hindi
            "बुखार", "तापमान", "ज्वर"
        ],
        "cold": [
            "cold", "runny nose", "stuffy nose", "blocked nose",
            "nasal congestion",
            # Hindi
            "ठंडा", "जुकाम", "नाक बह रही है", "नाक बंद"
        ],
        "sore_throat": [
            "sore throat", "throat hurts", "my throat hurts",
            "pain in my throat", "scratchy throat", "throat pain",
            # Hindi
            "गले में दर्द", "गला खराब", "गले में खराश"
        ],
        "cough": [
            "cough", "bad cough", "continuous cough", "coughing a lot",
            "persistent cough",
            # Hindi
            "खांसी", "खाँसी"
        ],
        "stomach_pain": [
            "stomach pain", "stomach hurts", "tummy ache", "belly pain",
            "abdominal pain", "stomach ache", "pain in my stomach",
            # Hindi
            "पेट दर्द", "पेट में दर्द", "उदर दर्द"
        ],
        "nausea": [
            "nausea", "feel like vomiting", "feel sick to my stomach",
            "want to throw up", "feeling nauseous", "feeling queasy",
            # Hindi
            "मतली", "उल्टी जैसा लग रहा है", "जी मिचलाना"
        ],
        "muscle_pain": [
            "muscle pain", "sore muscles", "muscle soreness", "muscle ache",
            "muscle aches", "aching muscles",
            # Hindi
            "मांसपेशियों में दर्द", "मांसपेशी दर्द"
        ],
        "burn": [
            "burn", "burned my hand", "burned my skin", "got burned",
            "burn injury",
            # Hindi
            "जलन", "जला हुआ", "घाव"
        ],
        "cut": [
            "cut", "small cut", "got a cut", "paper cut", "minor cut",
            "cut wound",
            # Hindi
            "कट", "घाव", "चोट"
        ]
    }
    
    # First, try exact match (after normalization)
    text_normalized = re.sub(r"\s+", " ", text).strip()
    for canonical, variants in mappings.items():
        for v in variants:
            v_normalized = re.sub(r"\s+", " ", v.lower().strip())
            if text_normalized == v_normalized:
                logger.debug(f"Normalized '{raw}' -> '{canonical}' (exact match)")
                return canonical
    
    # Then try substring match (if the text contains the variant)
    for canonical, variants in mappings.items():
        for v in variants:
            if v.lower() in text_normalized or text_normalized in v.lower():
                logger.debug(f"Normalized '{raw}' -> '{canonical}' (substring match)")
                return canonical
    
    # Fallback: if text already matches a KB key exactly
    kb_keys = kb.list_all_keys() if kb else []
    if text_normalized in [k.lower() for k in kb_keys]:
        logger.debug(f"Normalized '{raw}' -> '{text_normalized}' (KB key match)")
        return text_normalized
    
    # If no match found, return the normalized text as-is
    # The action will handle the fallback
    logger.debug(f"Could not normalize '{raw}', returning as-is")
    return text_normalized


class ActionProvideSymptomAdvice(Action):
    """Custom action to provide symptom-specific advice from knowledge base."""

    def name(self) -> Text:
        """Return the name of the action."""
        return "action_provide_symptom_advice"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        """
        Execute the action to provide symptom advice.

        Args:
            dispatcher: Rasa dispatcher for sending messages
            tracker: Rasa tracker for accessing slots and metadata
            domain: Rasa domain configuration

        Returns:
            List of events (SlotSet, etc.)
        """
        # Get slots
        symptom = tracker.get_slot("symptom")
        ailment = tracker.get_slot("ailment")
        severity = tracker.get_slot("severity")
        duration = tracker.get_slot("duration")
        
        # Language: from slot or metadata, default to "en"
        lang = tracker.get_slot("language") or "en"
        lang = lang.lower()
        if lang not in ("en", "hi"):
            lang = "en"
        
        # If slot is not set, try to get from metadata as fallback
        if lang == "en":
            try:
                metadata = tracker.latest_message.metadata or {}
                meta_lang = metadata.get("preferred_language")
                if isinstance(meta_lang, str) and meta_lang.lower() in ("en", "hi"):
                    lang = meta_lang.lower()
                    logger.info(f"Using language from metadata: {lang}")
            except Exception as e:
                logger.debug(f"Could not get language from metadata: {e}")
        
        language = lang
        
        # Determine which key to look up and normalize it
        raw_symptom = symptom
        raw_ailment = ailment
        
        # Fallback: If no symptom/ailment extracted, try to get from latest user message
        if not raw_symptom and not raw_ailment:
            try:
                # Try multiple ways to get the latest user message
                latest_user_message = None
                latest_message_data = tracker.latest_message
                
                if latest_message_data:
                    if hasattr(latest_message_data, "get") and callable(getattr(latest_message_data, "get", None)):
                        latest_user_message = latest_message_data.get("text", "")
                    elif hasattr(latest_message_data, "text"):
                        latest_user_message = latest_message_data.text
                    elif isinstance(latest_message_data, dict):
                        latest_user_message = latest_message_data.get("text", "")
                
                # Also try getting from events
                if not latest_user_message:
                    events = tracker.events
                    for event in reversed(events):
                        if hasattr(event, "text"):
                            latest_user_message = event.text
                            break
                        elif isinstance(event, dict) and "text" in event:
                            latest_user_message = event.get("text")
                            break
                
                if latest_user_message and latest_user_message.strip():
                    # Try to normalize the entire message as a symptom
                    raw_symptom = latest_user_message.strip()
                    logger.info(f"No symptom extracted, using raw message: {raw_symptom}")
            except Exception as e:
                logger.debug(f"Could not get latest user message: {e}")
        
        # Normalize the symptom/ailment to canonical KB key
        canonical_symptom = None
        if raw_symptom:
            canonical_symptom = normalize_symptom(raw_symptom)
        elif raw_ailment:
            canonical_symptom = normalize_symptom(raw_ailment)
        
        lookup_key = canonical_symptom
        
        logger.info(f"Raw symptom: {raw_symptom}, Raw ailment: {raw_ailment}")
        logger.info(f"Normalized to: {lookup_key}, Language: {language}")
        
        if not lookup_key:
            # No symptom or ailment provided
            if language == "hi":
                dispatcher.utter_message(
                    text="मैं आपकी मदद करना चाहूंगा, लेकिन मुझे यह जानना होगा कि आप कौन सा लक्षण अनुभव कर रहे हैं। "
                         "क्या आप इसके बारे में अधिक बता सकते हैं?"
                )
            else:
                dispatcher.utter_message(
                    text="I'd like to help, but I need to know what symptom or ailment you're experiencing. "
                         "Can you tell me more about it?"
                )
            return []

        # Get advice from KB
        if not kb:
            if language == "hi":
                dispatcher.utter_message(
                    text="मुझे क्षमा करें, मैं अभी ज्ञान आधार तक नहीं पहुँच सकता। कृपया एक स्वास्थ्य सेवा प्रदाता से परामर्श करें।"
                )
            else:
                dispatcher.utter_message(
                    text="I'm sorry, I can't access my knowledge base right now. Please consult a healthcare provider."
                )
            return []
        
        # Try to get advice using the normalized key
        advice = kb.get_advice(lookup_key, language) if lookup_key else None
        
        if not advice:
            # Try searching for similar keys
            if lookup_key:
                search_results = kb.search(lookup_key)
                if search_results:
                    # Use the first match
                    advice = kb.get_advice(search_results[0], language)
                    logger.debug(f"Found advice via search: {search_results[0]}")
        
        if advice:
            # Build response message
            response_parts = []
            
            # Self-care tips
            if advice.get("self_care"):
                if language == "hi":
                    response_parts.append("**स्व-देखभाल सुझाव:**")
                else:
                    response_parts.append("**Self-Care Tips:**")
                
                for i, tip in enumerate(advice["self_care"], 1):
                    response_parts.append(f"{i}. {tip}")
            
            # Red flags
            if advice.get("red_flags"):
                response_parts.append("")  # Empty line
                if language == "hi":
                    response_parts.append("**⚠️ चेतावनी - तुरंत डॉक्टर से संपर्क करें यदि:**")
                else:
                    response_parts.append("**⚠️ Red Flags - Seek Immediate Medical Attention If:**")
                
                for i, flag in enumerate(advice["red_flags"], 1):
                    response_parts.append(f"{i}. {flag}")
            
            # Disclaimer
            response_parts.append("")  # Empty line
            disclaimer = advice.get("disclaimer", "")
            if disclaimer:
                response_parts.append(disclaimer)
            else:
                if language == "hi":
                    response_parts.append("⚠️ **महत्वपूर्ण**: यह जानकारी केवल सामान्य मार्गदर्शन के लिए है और पेशेवर चिकित्सा सलाह का विकल्प नहीं है।")
                else:
                    response_parts.append("⚠️ **Important**: This information is for general guidance only and not a substitute for professional medical advice.")
            
            # Send the message
            message = "\n".join(response_parts)
            dispatcher.utter_message(text=message)
            
        else:
            # No advice found in KB
            symptom_display = raw_symptom or raw_ailment or lookup_key or "your symptom"
            if language == "hi":
                dispatcher.utter_message(
                    text=f"मुझे '{symptom_display}' के बारे में मेरे ज्ञान आधार में विशिष्ट जानकारी नहीं मिली। "
                         "व्यक्तिगत सलाह के लिए, कृपया एक स्वास्थ्य सेवा प्रदाता से परामर्श करें।"
                )
            else:
                dispatcher.utter_message(
                    text=f"I don't have specific information about '{symptom_display}' in my knowledge base. "
                         "For personalized advice, please consult a healthcare provider."
                )
            
            # Always include disclaimer
            if language == "hi":
                dispatcher.utter_message(
                    text="⚠️ **महत्वपूर्ण**: हमेशा लगातार, गंभीर, या चिंताजनक लक्षणों के लिए पेशेवर चिकित्सा सहायता लें।"
                )
            else:
                dispatcher.utter_message(
                    text="⚠️ **Important**: Always seek professional medical help for persistent, severe, or concerning symptoms."
                )
        
        # Clear slots after providing advice (optional - you may want to keep them for context)
        return [
            SlotSet("symptom", None),
            SlotSet("ailment", None),
            SlotSet("severity", None),
            SlotSet("duration", None)
        ]


class ActionSetLanguage(Action):
    """Custom action to set language slot from metadata."""
    
    def name(self) -> Text:
        """Return the name of the action."""
        return "action_set_language"
    
    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        """
        Set language slot from metadata if available.
        
        This action should be called early in the conversation to set the language
        based on the user's profile preference.
        """
        # Default language
        lang = "en"
        
        # Try metadata first
        try:
            metadata = tracker.latest_message.metadata or {}
            meta_lang = metadata.get("preferred_language")
            if isinstance(meta_lang, str) and meta_lang.lower() in ("en", "hi"):
                lang = meta_lang.lower()
            else:
                # Fallback to existing slot value if present
                slot_lang = tracker.get_slot("language")
                if isinstance(slot_lang, str) and slot_lang.lower() in ("en", "hi"):
                    lang = slot_lang.lower()
        except Exception as e:
            logger.warning(f"Could not get language from metadata: {e}")
            # Fallback to existing slot value
            slot_lang = tracker.get_slot("language")
            if isinstance(slot_lang, str) and slot_lang.lower() in ("en", "hi"):
                lang = slot_lang.lower()
        
        logger.info(f"Setting language slot to: {lang}")
        return [SlotSet("language", lang)]
