/**
 * Admin dashboard charts initialization
 */

(function() {
    'use strict';

    // Get JWT token for API requests
    function getToken() {
        const cookies = document.cookie.split(';');
        for (let cookie of cookies) {
            const [name, value] = cookie.trim().split('=');
            if (name === 'access_token') {
                return value;
            }
        }
        return localStorage.getItem('access_token');
    }

    // Fetch data with authentication
    async function fetchWithAuth(url) {
        const token = getToken();
        const headers = {
            'Content-Type': 'application/json'
        };
        
        if (token) {
            headers['Authorization'] = `Bearer ${token}`;
        }

        try {
            const response = await fetch(url, { headers });
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            return await response.json();
        } catch (error) {
            console.error('Error fetching data:', error);
            return null;
        }
    }

    // Initialize conversations chart
    async function initConversationsChart() {
        const canvas = document.getElementById('conversationsChart');
        if (!canvas) return;

        const data = await fetchWithAuth('/admin/api/stats/conversations_by_day?days=30');
        if (!data || !Array.isArray(data) || data.length === 0) {
            canvas.parentElement.innerHTML = '<p class="text-muted text-center p-4">No conversation data available yet. Start chatting to see statistics!</p>';
            return;
        }

        const labels = data.map(item => {
            if (!item.date) return 'Unknown';
            // Handle both ISO date strings (YYYY-MM-DD) and Date objects
            let date;
            if (typeof item.date === 'string') {
                // If it's already in YYYY-MM-DD format, parse it
                if (item.date.match(/^\d{4}-\d{2}-\d{2}$/)) {
                    date = new Date(item.date + 'T00:00:00'); // Add time to avoid timezone issues
                } else {
                    date = new Date(item.date);
                }
            } else {
                date = item.date;
            }
            if (isNaN(date.getTime())) {
                // If parsing failed, try to format the string directly
                if (typeof item.date === 'string' && item.date.match(/^\d{4}-\d{2}-\d{2}$/)) {
                    const parts = item.date.split('-');
                    return `${new Date(2000, parseInt(parts[1]) - 1, 1).toLocaleDateString('en-US', { month: 'short' })} ${parts[2]}`;
                }
                return item.date;
            }
            return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
        });
        const values = data.map(item => item.count || 0);

        new Chart(canvas, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Conversations',
                    data: values,
                    borderColor: 'rgb(75, 192, 192)',
                    backgroundColor: 'rgba(75, 192, 192, 0.2)',
                    tension: 0.1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                plugins: {
                    legend: {
                        display: true,
                        position: 'top'
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            stepSize: 1
                        }
                    }
                }
            }
        });
    }

    // Initialize symptoms chart
    async function initSymptomsChart() {
        const canvas = document.getElementById('symptomsChart');
        if (!canvas) return;

        const data = await fetchWithAuth('/admin/api/stats/top_symptoms?limit=5');
        if (!data || !Array.isArray(data) || data.length === 0) {
            canvas.parentElement.innerHTML = '<p class="text-muted text-center p-4">No symptom data available yet. Users need to mention symptoms in conversations.</p>';
            return;
        }

        const labels = data.map(item => item.symptom || 'Unknown');
        const values = data.map(item => item.count || 0);

        new Chart(canvas, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Conversations',
                    data: values,
                    backgroundColor: [
                        'rgba(255, 99, 132, 0.6)',
                        'rgba(54, 162, 235, 0.6)',
                        'rgba(255, 206, 86, 0.6)',
                        'rgba(75, 192, 192, 0.6)',
                        'rgba(153, 102, 255, 0.6)'
                    ],
                    borderColor: [
                        'rgba(255, 99, 132, 1)',
                        'rgba(54, 162, 235, 1)',
                        'rgba(255, 206, 86, 1)',
                        'rgba(75, 192, 192, 1)',
                        'rgba(153, 102, 255, 1)'
                    ],
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                plugins: {
                    legend: {
                        display: false
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            stepSize: 1
                        }
                    }
                }
            }
        });
    }

    // Initialize all charts when DOM is ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => {
            initConversationsChart();
            initSymptomsChart();
        });
    } else {
        initConversationsChart();
        initSymptomsChart();
    }
})();

