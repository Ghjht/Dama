var boardState = null;
var selectedCell = null;
var currentPlayer = 1;
var myPlayerNum = null;
var mustCapturePos = null;
var gameActive = true;
var timePerMove = 0;
var timeLeft = 0;
var timerInterval = null;

function getCell(row, col) {
    return document.querySelector('.cell[data-row="' + row + '"][data-col="' + col + '"]');
}

function getPiece(row, col) {
    var cell = getCell(row, col);
    return cell ? cell.querySelector('.piece') : null;
}

function renderBoard(board) {
    var boardEl = document.getElementById('board');
    boardEl.innerHTML = '';
    for (var r = 0; r < 8; r++) {
        for (var c = 0; c < 8; c++) {
            var cell = document.createElement('div');
            cell.className = 'cell';
            cell.classList.add((r + c) % 2 === 0 ? 'light' : 'dark');
            cell.dataset.row = r;
            cell.dataset.col = c;
            var piece = board[r][c];
            if (piece !== 0) {
                var pieceEl = document.createElement('div');
                pieceEl.className = 'piece';
                if (piece === 1 || piece === 3) {
                    pieceEl.classList.add('player1');
                } else {
                    pieceEl.classList.add('player2');
                }
                if (piece === 3 || piece === 4) {
                    pieceEl.classList.add('king');
                }
                cell.appendChild(pieceEl);
            }
            boardEl.appendChild(cell);
        }
    }
    if (myPlayerNum === currentPlayer && gameActive) {
        enableClicks();
    } else {
        disableClicks();
    }
    updateTurnIndicator();
}

function updateTurnIndicator() {
    var el = document.getElementById('turn-indicator');
    if (el) {
        el.textContent = 'Turn: Player ' + currentPlayer;
    }
    var p1 = document.getElementById('player1-info');
    var p2 = document.getElementById('player2-info');
    if (p1) p1.classList.toggle('active-turn', currentPlayer === 1);
    if (p2) p2.classList.toggle('active-turn', currentPlayer === 2);
}

function enableClicks() {
    document.querySelectorAll('.cell.dark').forEach(function(c) {
        c.classList.add('playable');
    });
}

function disableClicks() {
    document.querySelectorAll('.cell.dark').forEach(function(c) {
        c.classList.remove('playable');
    });
}

function clearHighlights() {
    document.querySelectorAll('.cell.selected, .cell.highlight, .cell.last-move').forEach(function(c) {
        c.classList.remove('selected', 'highlight', 'last-move');
    });
    document.querySelectorAll('.piece.selected').forEach(function(p) {
        p.classList.remove('selected');
    });
}

document.addEventListener('click', function(e) {
    var cell = e.target.closest('.cell');
    if (!cell || !cell.classList.contains('playable') || !gameActive) return;
    var row = parseInt(cell.dataset.row);
    var col = parseInt(cell.dataset.col);
    var piece = cell.querySelector('.piece');

    if (selectedCell !== null) {
        var sr = selectedCell.row;
        var sc = selectedCell.col;
        clearHighlights();
        if (sr === row && sc === col) {
            selectedCell = null;
            return;
        }
        selectedCell = null;
        makeMove(sr, sc, row, col);
    } else if (piece) {
        var pNum = currentUserToPlayer(piece);
        if (pNum === myPlayerNum) {
            selectedCell = { row: row, col: col };
            cell.classList.add('selected');
            piece.classList.add('selected');
            showValidMoves(row, col);
        }
    }
});

function currentUserToPlayer(piece) {
    if (!piece) return 0;
    if (piece.classList.contains('player1')) return 1;
    if (piece.classList.contains('player2')) return 2;
    return 0;
}

function showValidMoves(row, col) {
    var apiUrl = '/game/api/' + GAME_ID;
    fetch(apiUrl)
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data.error) return;
            var normalMoves = [];
            var captureMoves = [];
            var board = data.board;
            var piece = board[row][col];
            if (piece === 0) return;
            var player = (piece === 1 || piece === 3) ? 1 : 2;
            var isKing = (piece === 3 || piece === 4);
            var directions = [];
            if (isKing) {
                directions = [[-1,-1],[-1,1],[1,-1],[1,1]];
            } else {
                var fwd = (player === 1) ? -1 : 1;
                directions = [[fwd,-1],[fwd,1]];
            }
            for (var d = 0; d < directions.length; d++) {
                var dr = directions[d][0], dc = directions[d][1];
                if (isKing) {
                    var opponentFound = false;
                    var mr = row + dr, mc = col + dc;
                    while (mr >= 0 && mr < 8 && mc >= 0 && mc < 8) {
                        if (board[mr][mc] !== 0) {
                            if (!opponentFound && ((board[mr][mc] === 1 || board[mr][mc] === 3) ? 1 : 2) !== player) {
                                opponentFound = true;
                            } else {
                                break;
                            }
                            var lr = mr + dr, lc = mc + dc;
                            while (lr >= 0 && lr < 8 && lc >= 0 && lc < 8 && board[lr][lc] === 0) {
                                captureMoves.push([lr, lc]);
                                lr += dr;
                                lc += dc;
                            }
                            break;
                        } else if (!opponentFound) {
                            normalMoves.push([mr, mc]);
                        }
                        mr += dr;
                        mc += dc;
                    }
                } else {
                    var mr = row + dr, mc = col + dc;
                    var lr = row + 2*dr, lc = col + 2*dc;
                    if (lr >= 0 && lr < 8 && lc >= 0 && lc < 8 &&
                        mr >= 0 && mr < 8 && mc >= 0 && mc < 8) {
                        if (board[lr][lc] === 0 && board[mr][mc] !== 0) {
                            var opp = (board[mr][mc] === 1 || board[mr][mc] === 3) ? 1 : 2;
                            if (opp !== player) {
                                captureMoves.push([lr, lc]);
                            }
                        }
                    }
                    if (mr >= 0 && mr < 8 && mc >= 0 && mc < 8 && board[mr][mc] === 0) {
                        normalMoves.push([mr, mc]);
                    }
                }
            }
            if (captureMoves.length > 0) {
                if (mustCapturePos && (row !== mustCapturePos[0] || col !== mustCapturePos[1])) {
                    return;
                }
                for (var i = 0; i < captureMoves.length; i++) {
                    var c = getCell(captureMoves[i][0], captureMoves[i][1]);
                    if (c) c.classList.add('highlight');
                }
            } else {
                for (var j = 0; j < normalMoves.length; j++) {
                    var c2 = getCell(normalMoves[j][0], normalMoves[j][1]);
                    if (c2) c2.classList.add('highlight');
                }
            }
        });
}

function makeMove(fromRow, fromCol, toRow, toCol) {
    fetch('/game/move/' + GAME_ID, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ from_row: fromRow, from_col: fromCol, to_row: toRow, to_col: toCol })
    })
    .then(function(r) { return r.json(); })
    .then(function(data) {
        if (data.error) {
            return;
        }
        if (data.status === 'multi_capture') {
            boardState = data.board;
            mustCapturePos = data.must_capture_pos;
            renderBoard(data.board);
            getCell(data.must_capture_pos[0], data.must_capture_pos[1]).classList.add('selected');
            var pieceEl = getPiece(data.must_capture_pos[0], data.must_capture_pos[1]);
            if (pieceEl) pieceEl.classList.add('selected');
            selectedCell = { row: data.must_capture_pos[0], col: data.must_capture_pos[1] };
            showValidMoves(data.must_capture_pos[0], data.must_capture_pos[1]);
        } else if (data.status === 'won') {
            gameActive = false;
            boardState = data.board;
            renderBoard(data.board);
            var statusEl = document.getElementById('game-status');
            if (statusEl) {
                if (data.winner === myPlayerNum) {
                    statusEl.textContent = 'You Won!';
                    statusEl.style.color = '#4ecca3';
                    statusEl.style.fontSize = '24px';
                    statusEl.style.fontWeight = 'bold';
                } else {
                    statusEl.textContent = 'You Lost!';
                    statusEl.style.color = '#e94560';
                    statusEl.style.fontSize = '24px';
                    statusEl.style.fontWeight = 'bold';
                }
            }
        } else if (data.status === 'ok') {
            boardState = data.board;
            currentPlayer = data.current_turn;
            mustCapturePos = null;
            renderBoard(data.board);
        }
    });
}

function pollGame() {
    if (!gameActive) return;
    fetch('/game/api/' + GAME_ID)
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data.error) return;
            if (data.state === 'finished') {
                gameActive = false;
                if (timerInterval) clearInterval(timerInterval);
                renderBoard(data.board);
                var statusEl = document.getElementById('game-status');
                if (statusEl) {
                    statusEl.textContent = 'Game Over';
                    statusEl.style.color = '#f0a500';
                    statusEl.style.fontSize = '24px';
                    statusEl.style.fontWeight = 'bold';
                }
                return;
            }
            currentPlayer = data.current_turn;
            mustCapturePos = data.must_capture_pos;
            updateTimer(data);
            if (JSON.stringify(data.board) !== JSON.stringify(boardState)) {
                boardState = data.board;
                renderBoard(data.board);
            }
        });
}

function updateTimer(data) {
    var el = document.getElementById('timer-display');
    if (!el) return;
    if (data.time_per_move > 0 && data.time_left !== null && data.state === 'playing') {
        el.style.display = 'block';
        timePerMove = data.time_per_move;
        timeLeft = data.time_left;
        var mins = Math.floor(timeLeft / 60);
        var secs = timeLeft % 60;
        el.textContent = mins + ':' + (secs < 10 ? '0' : '') + secs;
        el.className = 'timer';
        if (timeLeft <= 30) el.classList.add('timer-critical');
        else if (timeLeft <= 60) el.classList.add('timer-warning');
    } else {
        el.style.display = 'none';
    }
}

function startTimerTick() {
    if (timerInterval) clearInterval(timerInterval);
    timerInterval = setInterval(function() {
        if (!gameActive) return;
        var el = document.getElementById('timer-display');
        if (!el || el.style.display === 'none') return;
        timeLeft--;
        if (timeLeft < 0) timeLeft = 0;
        var mins = Math.floor(timeLeft / 60);
        var secs = timeLeft % 60;
        el.textContent = mins + ':' + (secs < 10 ? '0' : '') + secs;
        el.className = 'timer';
        if (timeLeft <= 30) el.classList.add('timer-critical');
        else if (timeLeft <= 60) el.classList.add('timer-warning');
        if (timeLeft <= 0 && myPlayerNum === currentPlayer) {
            fetch('/game/timeout/' + GAME_ID)
                .then(function(r) { return r.json(); })
                .then(function(data) {
                    if (data.status === 'timeout') {
                        gameActive = false;
                        var statusEl = document.getElementById('game-status');
                        if (statusEl) {
                            statusEl.textContent = 'Time\'s up! ' + (data.winner === myPlayerNum ? 'You win!' : 'You lose!');
                            statusEl.style.fontSize = '24px';
                            statusEl.style.fontWeight = 'bold';
                            statusEl.style.color = data.winner === myPlayerNum ? '#4ecca3' : '#e94560';
                        }
                    }
                });
        }
    }, 1000);
}

fetch('/game/api/' + GAME_ID)
    .then(function(r) { return r.json(); })
    .then(function(data) {
        if (data.error) return;
        boardState = data.board;
        currentPlayer = data.current_turn;
        myPlayerNum = data.player_num;
        mustCapturePos = data.must_capture_pos;
        gameActive = data.state === 'playing';
        renderBoard(data.board);
        updateTimer(data);
        if (gameActive && data.time_per_move > 0) startTimerTick();
        if (data.state === 'finished') {
            var statusEl = document.getElementById('game-status');
            if (statusEl) {
                statusEl.textContent = 'Game Over';
                statusEl.style.color = '#f0a500';
                statusEl.style.fontSize = '24px';
                statusEl.style.fontWeight = 'bold';
            }
        }
    });

setInterval(pollGame, 2000);
