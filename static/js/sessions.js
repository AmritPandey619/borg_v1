class SessionManager {
    constructor() {
        this.sessionsList = document.getElementById('sessions-list');
        this.sessionId = sessionStorage.getItem('session_id') || null;
        this.chatMessages = document.getElementById('chat-messages');
    }

    async loadSessions() {
        try {
            const response = await fetch('/sessions');
            if (!response.ok) throw new Error('Failed to load sessions');

            const sessions = await response.json();
            this.sessionsList.innerHTML = '';
            sessions.forEach(session => {
                const sessionItem = document.createElement('div');
                sessionItem.className = 'session-item';
                sessionItem.setAttribute('data-session-id', session.session_id);
                if (session.session_id === this.sessionId) {
                    sessionItem.classList.add('active');
                }

                // Create container for title and delete button
                const contentContainer = document.createElement('div');
                contentContainer.className = 'session-content';

                // Add title
                const titleSpan = document.createElement('span');
                titleSpan.className = 'session-title';
                titleSpan.textContent = session.title || 'New Chat';
                contentContainer.appendChild(titleSpan);

                // Add delete button
                const deleteButton = document.createElement('button');
                deleteButton.className = 'delete-session';
                deleteButton.innerHTML = '×';
                deleteButton.setAttribute('aria-label', 'Delete session');
                deleteButton.addEventListener('click', (e) => {
                    e.stopPropagation(); // Prevent session selection when clicking delete
                    this.deleteSession(session.session_id);
                });
                contentContainer.appendChild(deleteButton);

                sessionItem.appendChild(contentContainer);

                // Add click handler for session selection
                sessionItem.addEventListener('click', () => {
                    document.querySelectorAll('.session-item').forEach(item => {
                        item.classList.remove('active');
                    });
                    sessionItem.classList.add('active');
                    this.sessionId = session.session_id;
                    sessionStorage.setItem('session_id', this.sessionId);
                    this.loadChatHistory(this.sessionId);
                });

                this.sessionsList.appendChild(sessionItem);
            });
        } catch (error) {
            console.error('Error loading sessions:', error);
        }
    }

    async deleteSession(sessionId) {
        if (!confirm('Are you sure you want to delete this session?')) {
            return;
        }

        try {
            const response = await fetch(`/sessions/${sessionId}`, {
                method: 'DELETE',
                headers: {
                    'Session-ID': sessionId
                }
            });

            if (!response.ok) throw new Error('Failed to delete session');

            // If the deleted session was active, clear the chat and create a new session
            if (sessionId === this.sessionId) {
                this.chatMessages.innerHTML = '';
                this.sessionId = null;
                sessionStorage.removeItem('session_id');
                await this.createNewChat();
            } else {
                // Just reload the sessions list
                await this.loadSessions();
            }
        } catch (error) {
            console.error('Error deleting session:', error);
            alert('Failed to delete session. Please try again.');
        }
    }

    async loadChatHistory(sessionid) {
        this.sessionId = sessionid || sessionStorage.getItem('session_id') || null;
        try {
            const response = await fetch('/history', {
                headers: {
                    'Session-ID': this.sessionId
                }
            });
            if (!response.ok) throw new Error('Failed to load chat history');

            const history = await response.json();
            this.chatMessages.innerHTML = '';
            history.forEach(message => {
                messageHandler.addMessage(message.content, message.role === 'user', message.timestamp);
            });
        } catch (error) {
            console.error("Error loading chat history:", error);
        }
    }

    async createNewChat() {
        try {
            const response = await fetch('/generate', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Session-ID': 'null',
                },
                body: JSON.stringify({ message: '', model: 'gemini-pro' }),
            });

            if (!response.ok) throw new Error('Failed to start new chat');
            const data = await response.json();

            if (data.session_id) {
                this.sessionId = data.session_id;
                sessionStorage.setItem('session_id', this.sessionId);
                this.chatMessages.innerHTML = '';
                await this.loadSessions();
                this.setActiveSession(data.session_id);
            }
        } catch (error) {
            console.error('Error starting new chat:', error);
        }
    }

    setActiveSession(sessionId) {
        document.querySelectorAll('.session-item').forEach(item => {
            item.classList.remove('active');
        });
        const activeItem = Array.from(document.querySelectorAll('.session-item'))
            .find(item => item.getAttribute('data-session-id') === sessionId);
        if (activeItem) {
            activeItem.classList.add('active');
        }
    }

    updateSessionTitle(sessionId, newTitle) {
        const sessionItem = Array.from(document.querySelectorAll('.session-item'))
            .find(item => item.getAttribute('data-session-id') === sessionId);
        if (sessionItem) {
            sessionItem.textContent = newTitle;
        }
    }
}

const sessionManager = new SessionManager(); 