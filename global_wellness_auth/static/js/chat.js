/**
 * Chat interface JavaScript for Wellness Assistant
 */

(function() {
    'use strict';

    // DOM elements - check if they exist
    const chatForm = document.getElementById('chat-form');
    const messageInput = document.getElementById('message-input');
    const chatMessages = document.getElementById('chat-messages');
    const loadingIndicator = document.getElementById('loading-indicator');
    const errorMessage = document.getElementById('error-message');
    const sendButton = document.getElementById('send-button');
    
    // Check if required elements exist
    if (!chatForm || !messageInput || !chatMessages) {
        console.error('Chat elements not found!', {
            chatForm: !!chatForm,
            messageInput: !!messageInput,
            chatMessages: !!chatMessages
        });
        return;
    }
    
    // Session management
    let sessionId = localStorage.getItem('chat_session_id') || '';
    let lastBotMessageId = null; // Track the last bot message for feedback

    /**
     * Scroll chat to bottom
     */
    function scrollToBottom() {
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    /**
     * Add a message to the chat window
     * @param {string} text - Message text
     * @param {string} type - Message type: 'user' or 'bot'
     * @returns {HTMLElement} The message div element
     */
    function addMessage(text, type = 'bot') {
        if (!text || !text.trim()) {
            console.warn('Attempted to add empty message');
            return null;
        }
        
        if (!chatMessages) {
            console.error('chatMessages element not found');
            return null;
        }
        
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${type}-message mb-3`;
        
        const bubbleDiv = document.createElement('div');
        bubbleDiv.className = `message-bubble ${type}-bubble`;
        
        if (type === 'bot') {
            bubbleDiv.innerHTML = `<strong>Wellness Assistant:</strong> ${escapeHtml(text)}`;
            lastBotMessageId = messageDiv;
        } else {
            bubbleDiv.innerHTML = escapeHtml(text);
        }
        
        // Append bubble first
        messageDiv.appendChild(bubbleDiv);
        
        // Add feedback UI after bot message (only for bot messages)
        if (type === 'bot') {
            const feedbackDiv = createFeedbackUI(messageDiv);
            messageDiv.appendChild(feedbackDiv);
        }
        
        chatMessages.appendChild(messageDiv);
        
        scrollToBottom();
        return messageDiv;
    }
    
    /**
     * Create feedback UI for a bot message
     * @param {HTMLElement} messageDiv - The message div to attach feedback to
     * @returns {HTMLElement} The feedback div element
     */
    function createFeedbackUI(messageDiv) {
        const feedbackDiv = document.createElement('div');
        feedbackDiv.className = 'feedback-ui mt-2';
        feedbackDiv.style.display = 'none'; // Hidden by default
        
        const feedbackPrompt = document.createElement('div');
        feedbackPrompt.className = 'text-muted small mb-2';
        feedbackPrompt.textContent = 'Was this response helpful?';
        
        const feedbackButtons = document.createElement('div');
        feedbackButtons.className = 'd-flex gap-2 align-items-center';
        
        // Create rating buttons (1-5)
        for (let i = 1; i <= 5; i++) {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'btn btn-sm btn-outline-primary feedback-rating';
            btn.textContent = i;
            btn.dataset.rating = i;
            btn.onclick = () => {
                // Mark as active (don't submit yet - wait for comment or explicit submit)
                feedbackDiv.querySelectorAll('.feedback-rating').forEach(b => {
                    b.classList.remove('active', 'btn-primary');
                    b.classList.add('btn-outline-primary');
                });
                btn.classList.add('active');
                btn.classList.remove('btn-outline-primary');
                btn.classList.add('btn-primary');
                
                // Don't submit immediately - allow user to add comment first
                // User can click "Submit Feedback" button to submit with rating only
            };
            feedbackButtons.appendChild(btn);
        }
        
        // Add "Add Comment" button
        const addCommentBtn = document.createElement('button');
        addCommentBtn.type = 'button';
        addCommentBtn.className = 'btn btn-sm btn-link text-muted';
        addCommentBtn.textContent = 'Add Comment';
        addCommentBtn.onclick = () => {
            const commentArea = feedbackDiv.querySelector('.comment-area');
            if (commentArea) {
                commentArea.style.display = commentArea.style.display === 'none' ? 'block' : 'none';
                if (commentArea.style.display === 'block') {
                    commentArea.querySelector('textarea').focus();
                }
            }
        };
        feedbackButtons.appendChild(addCommentBtn);
        
        // Add "Submit Feedback" button (for rating without comment)
        const submitFeedbackBtn = document.createElement('button');
        submitFeedbackBtn.type = 'button';
        submitFeedbackBtn.className = 'btn btn-sm btn-success ms-2';
        submitFeedbackBtn.textContent = 'Submit Feedback';
        submitFeedbackBtn.onclick = async () => {
            // Get selected rating
            const ratingBtn = feedbackDiv.querySelector('.feedback-rating.active');
            if (!ratingBtn) {
                showError('Please select a rating first.');
                return;
            }
            
            const rating = parseInt(ratingBtn.dataset.rating);
            await handleFeedback(rating, messageDiv, '');
        };
        feedbackButtons.appendChild(submitFeedbackBtn);
        
        const commentArea = document.createElement('div');
        commentArea.className = 'comment-area mt-2';
        commentArea.style.display = 'none';
        
        const commentInput = document.createElement('textarea');
        commentInput.className = 'form-control form-control-sm';
        commentInput.placeholder = 'Optional: Add a comment...';
        commentInput.rows = 2;
        
        const submitCommentBtn = document.createElement('button');
        submitCommentBtn.type = 'button';
        submitCommentBtn.className = 'btn btn-sm btn-primary mt-1';
        submitCommentBtn.textContent = 'Submit with Comment';
        submitCommentBtn.onclick = async () => {
            const comment = commentInput.value.trim();
            if (!comment) {
                showError('Please enter a comment.');
                return;
            }
            
            if (!sessionId) {
                showError('Session ID not available. Please refresh the page.');
                return;
            }
            
            // Get rating from selected rating button (required)
            const ratingBtn = feedbackDiv.querySelector('.feedback-rating.active');
            if (!ratingBtn) {
                showError('Please select a rating first.');
                return;
            }
            
            const rating = parseInt(ratingBtn.dataset.rating);
            
            // Submit feedback with both rating and comment
            try {
                const response = await fetch('/conversation/api/feedback', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        session_id: sessionId,
                        rating: rating,
                        comment: comment
                    })
                });
                
                const data = await response.json();
                
                if (response.ok && data.success) {
                    // Hide feedback UI and show thank you message
                    feedbackDiv.innerHTML = '<small class="text-success"><i class="bi bi-check-circle"></i> Thank you for your feedback!</small>';
                } else {
                    showError(data.error || 'Failed to submit feedback.');
                }
            } catch (error) {
                console.error('Error submitting feedback:', error);
                showError('Failed to submit feedback. Please try again.');
            }
        };
        
        commentArea.appendChild(commentInput);
        commentArea.appendChild(submitCommentBtn);
        
        feedbackDiv.appendChild(feedbackPrompt);
        feedbackDiv.appendChild(feedbackButtons);
        feedbackDiv.appendChild(commentArea);
        
        // Show feedback UI after a short delay
        setTimeout(() => {
            feedbackDiv.style.display = 'block';
        }, 500);
        
        return feedbackDiv;
    }
    
    /**
     * Handle feedback submission
     * @param {number|null} rating - Rating (1-5) or null if submitting comment
     * @param {HTMLElement} messageDiv - The message div
     * @param {string} comment - Optional comment text
     */
    async function handleFeedback(rating, messageDiv, comment = '') {
        if (!sessionId) {
            showError('Session ID not available. Please refresh the page.');
            return;
        }
        
        // If rating is provided, submit immediately
        if (rating !== null) {
            try {
                const response = await fetch('/conversation/api/feedback', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        session_id: sessionId,
                        rating: rating,
                        comment: comment || null
                    })
                });
                
                const data = await response.json();
                
                if (response.ok && data.success) {
                    // Hide feedback UI and show thank you message
                    const feedbackDiv = messageDiv.querySelector('.feedback-ui');
                    if (feedbackDiv) {
                        feedbackDiv.innerHTML = '<small class="text-success">✓ Thank you for your feedback!</small>';
                    }
                } else {
                    showError(data.error || 'Failed to submit feedback.');
                }
            } catch (error) {
                console.error('Error submitting feedback:', error);
                showError('Failed to submit feedback. Please try again.');
            }
        }
        // Note: Comment submission is handled by the submitCommentBtn onclick handler
    }

    /**
     * Escape HTML to prevent XSS
     * @param {string} text - Text to escape
     * @returns {string} Escaped text
     */
    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    /**
     * Show loading indicator
     */
    function showLoading() {
        if (loadingIndicator) loadingIndicator.style.display = 'block';
        if (sendButton) sendButton.disabled = true;
        if (messageInput) messageInput.disabled = true;
        scrollToBottom();
    }

    /**
     * Hide loading indicator
     */
    function hideLoading() {
        if (loadingIndicator) loadingIndicator.style.display = 'none';
        if (sendButton) sendButton.disabled = false;
        if (messageInput) messageInput.disabled = false;
    }

    /**
     * Show error message
     * @param {string} message - Error message to display
     */
    function showError(message) {
        if (errorMessage) {
            errorMessage.textContent = message;
            errorMessage.style.display = 'block';
            setTimeout(() => {
                if (errorMessage) errorMessage.style.display = 'none';
            }, 5000);
        } else {
            console.error('Error message element not found:', message);
        }
    }

    /**
     * Send message to the chatbot API
     * @param {string} message - User message
     */
    async function sendMessage(message) {
        if (!message || !message.trim()) {
            return;
        }

        // Add user message to chat
        addMessage(message, 'user');
        
        // Clear input
        messageInput.value = '';
        
        // Show loading
        showLoading();
        
        // Hide error if visible
        errorMessage.style.display = 'none';

        try {
            const requestBody = { message: message };
            if (sessionId) {
                requestBody.session_id = sessionId;
            }
            
            const response = await fetch('/conversation/api/message', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(requestBody)
            });

            const data = await response.json();
            console.log('Response data:', data); // Debug log

            // Update session ID if provided
            if (data.session_id) {
                sessionId = data.session_id;
                localStorage.setItem('chat_session_id', sessionId);
            }

            if (!response.ok) {
                // Handle error response
                if (data.messages && data.messages.length > 0) {
                    // Server returned error but with fallback messages
                    data.messages.forEach(msg => {
                        const text = msg.text || msg.message || JSON.stringify(msg);
                        if (text) {
                            addMessage(text, 'bot');
                        }
                    });
                } else {
                    showError(data.error || 'An error occurred. Please try again.');
                }
                return;
            }

            // Add bot responses
            if (data.messages && Array.isArray(data.messages)) {
                if (data.messages.length === 0) {
                    addMessage('I received your message but have no response. Please try again.', 'bot');
                } else {
                    data.messages.forEach(msg => {
                        // Try different possible fields for the message text
                        const text = msg.text || msg.message || (typeof msg === 'string' ? msg : null);
                        if (text) {
                            addMessage(text, 'bot');
                        } else {
                            console.warn('Message without text field:', msg);
                            // Fallback: try to extract any text from the message object
                            const fallbackText = JSON.stringify(msg);
                            addMessage(fallbackText, 'bot');
                        }
                    });
                }
            } else if (data.message) {
                // Handle single message response
                addMessage(data.message, 'bot');
            } else {
                console.error('Unexpected response format:', data);
                showError('Unexpected response format from server.');
            }

        } catch (error) {
            console.error('Error sending message:', error);
            showError('Failed to send message. Please check your connection and try again.');
            addMessage(
                'I\'m sorry, but I\'m having trouble connecting right now. Please try again in a moment.',
                'bot'
            );
        } finally {
            hideLoading();
            messageInput.focus();
        }
    }

    /**
     * Handle form submission
     */
    if (chatForm) {
        chatForm.addEventListener('submit', (e) => {
            e.preventDefault();
            const message = messageInput ? messageInput.value.trim() : '';
            if (message) {
                sendMessage(message);
            }
        });
    }

    /**
     * Handle Enter key (but allow Shift+Enter for new lines)
     */
    if (messageInput) {
        messageInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                if (chatForm) {
                    chatForm.dispatchEvent(new Event('submit'));
                }
            }
        });
    }

    // Initial scroll to bottom
    if (chatMessages) {
        scrollToBottom();
    }
    
    // Focus input on load
    if (messageInput) {
        messageInput.focus();
    }
})();

