// Main JavaScript for Memecoin Signal Bot

document.addEventListener('DOMContentLoaded', function() {
    // Check if we're on the dashboard page
    if (document.querySelector('#activeTokensTable')) {
        loadTokens();
        loadSignalHistory();
        
        // Set up auto-refresh
        setInterval(loadTokens, 60000); // Refresh tokens every minute
        setInterval(loadSignalHistory, 60000); // Refresh history every minute
    }
});

// Format market cap with appropriate suffix (K, M, B)
function formatMarketCap(value) {
    if (!value) return '$0';
    
    if (value >= 1000000000) {
        return '$' + (value / 1000000000).toFixed(2) + 'B';
    } else if (value >= 1000000) {
        return '$' + (value / 1000000).toFixed(2) + 'M';
    } else if (value >= 1000) {
        return '$' + (value / 1000).toFixed(2) + 'K';
    } else {
        return '$' + value.toFixed(2);
    }
}

// Format date in a readable format
function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleString();
}

// Truncate address for display
function truncateAddress(address) {
    if (!address) return '';
    return address.substring(0, 6) + '...' + address.substring(address.length - 4);
}

// Format performance as percentage with color
function formatPerformance(performance) {
    if (!performance) return '0%';
    
    const formatted = performance.toFixed(2) + '%';
    
    if (performance > 0) {
        return `<span class="performance-positive">+${formatted}</span>`;
    } else if (performance < 0) {
        return `<span class="performance-negative">${formatted}</span>`;
    } else {
        return formatted;
    }
}

// Generate risk level indicator
function generateRiskIndicator(level) {
    if (!level) level = 3;
    
    // Ensure level is between 1 and 5
    level = Math.max(1, Math.min(5, level));
    
    let circles = '';
    for (let i = 0; i < level; i++) {
        circles += '🔴';
    }
    
    return `<span class="risk-${level}">${circles}</span>`;
}

// Format confidence score
function formatConfidence(score) {
    if (!score) return '0%';
    
    // Determine color based on confidence level
    let colorClass = 'text-muted';
    if (score >= 80) {
        colorClass = 'text-success';
    } else if (score >= 60) {
        colorClass = 'text-info';
    } else if (score >= 40) {
        colorClass = 'text-warning';
    } else {
        colorClass = 'text-danger';
    }
    
    return `<span class="${colorClass}">${score.toFixed(1)}%</span>`;
}

// Format status badge
function formatStatus(status) {
    if (!status) return '';
    
    switch (status.toLowerCase()) {
        case 'buy':
            return '<span class="status-buy">BUY</span>';
        case 'take_profit':
            return '<span class="status-take-profit">TAKE PROFIT</span>';
        case 'sell':
            return '<span class="status-sell">SELL</span>';
        default:
            return status;
    }
}

// Load tokens from API
function loadTokens() {
    // Show refresh animation if exists
    const refreshIcon = document.querySelector('.refresh-icon');
    if (refreshIcon) {
        refreshIcon.classList.add('spinning');
    }
    
    fetch('/api/tokens')
        .then(response => response.json())
        .then(tokens => {
            // Update token counts
            const buyCount = tokens.filter(token => token.status === 'buy').length;
            const takeProfitCount = tokens.filter(token => token.status === 'take_profit').length;
            const sellCount = tokens.filter(token => token.status === 'sell').length;
            
            document.getElementById('activeSignalCount').textContent = buyCount;
            document.getElementById('takeProfitCount').textContent = takeProfitCount;
            document.getElementById('sellCount').textContent = sellCount;
            
            // Get table body
            const tableBody = document.getElementById('activeTokensTable');
            
            // Clear existing rows
            tableBody.innerHTML = '';
            
            // Only show active tokens (buy or take_profit)
            const activeTokens = tokens.filter(token => token.status === 'buy' || token.status === 'take_profit');
            
            if (activeTokens.length === 0) {
                tableBody.innerHTML = '<tr><td colspan="7" class="text-center">No active tokens found</td></tr>';
                return;
            }
            
            // Add rows for each token
            activeTokens.forEach(token => {
                const row = document.createElement('tr');
                row.innerHTML = `
                    <td>
                        ${token.name}
                        <div class="token-address">${truncateAddress(token.address)}</div>
                    </td>
                    <td>${token.symbol}</td>
                    <td>${formatMarketCap(token.market_cap)}</td>
                    <td>${formatStatus(token.status)}</td>
                    <td>${formatConfidence(token.confidence_score)}</td>
                    <td>${formatConfidence(token.social_score)}</td>
                    <td>${generateRiskIndicator(token.risk_level)}</td>
                `;
                tableBody.appendChild(row);
            });
        })
        .catch(error => {
            console.error('Error loading tokens:', error);
            document.getElementById('activeTokensTable').innerHTML = 
                '<tr><td colspan="7" class="text-center text-danger">Error loading token data</td></tr>';
        })
        .finally(() => {
            // Remove refresh animation
            if (refreshIcon) {
                refreshIcon.classList.remove('spinning');
            }
        });
}

// Load signal history from API
function loadSignalHistory() {
    fetch('/api/signals')
        .then(response => response.json())
        .then(signals => {
            // Get table body
            const tableBody = document.getElementById('signalHistoryTable');
            
            // Clear existing rows
            tableBody.innerHTML = '';
            
            if (signals.length === 0) {
                tableBody.innerHTML = '<tr><td colspan="6" class="text-center">No signal history found</td></tr>';
                return;
            }
            
            // Sort signals by timestamp (newest first)
            signals.sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp));
            
            // Get token details to map ID to name
            fetch('/api/tokens')
                .then(response => response.json())
                .then(tokens => {
                    const tokenMap = {};
                    tokens.forEach(token => {
                        tokenMap[token.id] = {
                            name: token.name,
                            symbol: token.symbol
                        };
                    });
                    
                    // Add rows for each signal
                    signals.forEach(signal => {
                        const tokenInfo = tokenMap[signal.token_id] || { name: 'Unknown', symbol: 'N/A' };
                        
                        const row = document.createElement('tr');
                        row.innerHTML = `
                            <td>${formatDate(signal.timestamp)}</td>
                            <td>${tokenInfo.name} (${tokenInfo.symbol})</td>
                            <td>${formatStatus(signal.signal_type)}</td>
                            <td>${formatMarketCap(signal.market_cap)}</td>
                            <td>${formatPerformance(signal.performance)}</td>
                            <td>${formatConfidence(signal.confidence_score)}</td>
                        `;
                        tableBody.appendChild(row);
                    });
                })
                .catch(error => {
                    console.error('Error loading token details:', error);
                    signals.forEach(signal => {
                        const row = document.createElement('tr');
                        row.innerHTML = `
                            <td>${formatDate(signal.timestamp)}</td>
                            <td>Token ID: ${signal.token_id}</td>
                            <td>${formatStatus(signal.signal_type)}</td>
                            <td>${formatMarketCap(signal.market_cap)}</td>
                            <td>${formatPerformance(signal.performance)}</td>
                            <td>${formatConfidence(signal.confidence_score)}</td>
                        `;
                        tableBody.appendChild(row);
                    });
                });
        })
        .catch(error => {
            console.error('Error loading signal history:', error);
            document.getElementById('signalHistoryTable').innerHTML = 
                '<tr><td colspan="6" class="text-center text-danger">Error loading signal history</td></tr>';
        });
}
