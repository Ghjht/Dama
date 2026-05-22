import json, os
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from models import db, User, Game, Transaction
from dama_game import DamaGame

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, template_folder=os.path.join(BASE_DIR, 'templates'), static_folder=os.path.join(BASE_DIR, 'static'))
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dama-secret-key-2024')
COMMISSION_RATE = 0.05
RIB = '011810000004200001293190'
BANK_NAME = 'Bank of Africa'
BANK_OWNER = 'Support'

db_url = os.environ.get('DATABASE_URL', '')
if db_url:
    app.config['SQLALCHEMY_DATABASE_URI'] = db_url
else:
    db_path = os.path.join(os.environ.get('VERCEL', '') and '/tmp' or BASE_DIR, 'database.db')
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + db_path.replace('\\', '/')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

with app.app_context():
    db.create_all()
    if not User.query.filter_by(is_admin=True).first():
        admin = User(username='admin', email='admin@dama.com', is_admin=True, balance=999999)
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        if User.query.filter_by(username=username).first():
            flash('Username already exists')
            return redirect(url_for('register'))
        if User.query.filter_by(email=email).first():
            flash('Email already exists')
            return redirect(url_for('register'))
        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash('Account created successfully')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and user.check_password(request.form['password']):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    games = Game.query.filter(
        db.or_(Game.player1_id == current_user.id, Game.player2_id == current_user.id)
    ).order_by(Game.created_at.desc()).limit(10).all()
    return render_template('dashboard.html', games=games)

@app.route('/deposit', methods=['GET', 'POST'])
@login_required
def deposit():
    if request.method == 'POST':
        amount = float(request.form['amount'])
        reference = request.form.get('reference', '')
        if amount <= 0:
            flash('Invalid amount')
            return redirect(url_for('deposit'))
        t = Transaction(user_id=current_user.id, amount=amount, type='deposit',
                       description=f'Pending deposit - ref: {reference}', status='pending')
        db.session.add(t)
        db.session.commit()
        flash(f'Deposit request for DH {amount:.2f} submitted. Waiting for admin confirmation.')
        return redirect(url_for('dashboard'))
    return render_template('deposit.html', rib=RIB, bank_name=BANK_NAME, bank_owner=BANK_OWNER)

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        current_user.first_name = request.form['first_name']
        current_user.last_name = request.form['last_name']
        current_user.rib = request.form['rib']
        if request.form.get('password'):
            current_user.set_password(request.form['password'])
        db.session.commit()
        flash('Profile updated')
        return redirect(url_for('dashboard'))
    return render_template('profile.html')

@app.route('/withdraw', methods=['GET', 'POST'])
@login_required
def withdraw():
    if request.method == 'POST':
        amount = float(request.form['amount'])
        if amount <= 0:
            flash('Invalid amount')
            return redirect(url_for('withdraw'))
        if current_user.balance < amount:
            flash('Insufficient balance')
            return redirect(url_for('withdraw'))
        if not current_user.rib:
            flash('Please set your RIB in Profile first')
            return redirect(url_for('profile'))
        t = Transaction(user_id=current_user.id, amount=-amount, type='withdrawal',
                       description=f'Pending withdrawal - RIB: {current_user.rib}',
                       status='pending')
        db.session.add(t)
        db.session.commit()
        flash('Withdrawal request submitted. Waiting for admin confirmation.')
        return redirect(url_for('dashboard'))
    return render_template('withdraw.html')

@app.route('/game/new', methods=['GET', 'POST'])
@login_required
def new_game():
    if request.method == 'POST':
        bet_amount = float(request.form['bet_amount'])
        if bet_amount <= 0:
            flash('Bet must be positive')
            return redirect(url_for('new_game'))
        if current_user.balance < bet_amount:
            flash('Insufficient balance')
            return redirect(url_for('new_game'))
        time_per_move = int(request.form.get('time_per_move', 0))
        game = Game(player1_id=current_user.id, bet_amount=bet_amount, state='waiting', time_per_move=time_per_move)
        game.board_state = DamaGame().serialize()
        game.current_turn = 1
        db.session.add(game)
        db.session.commit()
        flash('Game created, waiting for opponent')
        return redirect(url_for('dashboard'))
    return render_template('new_game.html')

@app.route('/game/join/<int:game_id>')
@login_required
def join_game(game_id):
    game = Game.query.get_or_404(game_id)
    if game.state != 'waiting':
        flash('Game already started')
        return redirect(url_for('dashboard'))
    if game.player1_id == current_user.id:
        flash('Cannot join your own game')
        return redirect(url_for('dashboard'))
    if current_user.balance < game.bet_amount:
        flash('Insufficient balance to join')
        return redirect(url_for('dashboard'))
    game.player2_id = current_user.id
    game.state = 'playing'
    dama = DamaGame()
    game.board_state = dama.serialize()
    game.current_turn = 1
    game.move_started_at = datetime.utcnow()
    db.session.commit()
    return redirect(url_for('play_game', game_id=game.id))

@app.route('/game/play/<int:game_id>')
@login_required
def play_game(game_id):
    game = Game.query.get_or_404(game_id)
    if current_user.id not in (game.player1_id, game.player2_id):
        flash('Not your game')
        return redirect(url_for('dashboard'))
    if game.state == 'finished':
        flash('Game is finished')
        return redirect(url_for('dashboard'))
    opponent_id = game.player1_id if game.player1_id != current_user.id else game.player2_id
    opponent = User.query.get(opponent_id) if opponent_id else None
    return render_template('game.html', game=game, opponent=opponent)

@app.route('/game/api/<int:game_id>')
@login_required
def game_api(game_id):
    game = Game.query.get_or_404(game_id)
    if current_user.id not in (game.player1_id, game.player2_id):
        return jsonify({'error': 'not authorized'})
    dama = DamaGame.deserialize(game.board_state)
    player_num = 1 if current_user.id == game.player1_id else 2
    now = datetime.utcnow()
    time_left = None
    if game.time_per_move > 0 and game.move_started_at:
        elapsed = (now - game.move_started_at).total_seconds()
        time_left = max(0, game.time_per_move * 60 - int(elapsed))
    return jsonify({
        'board': dama.board,
        'current_turn': game.current_turn,
        'player_num': player_num,
        'state': game.state,
        'must_capture_pos': dama.must_capture_pos,
        'time_per_move': game.time_per_move,
        'time_left': time_left,
        'move_started_at': game.move_started_at.isoformat() if game.move_started_at else None
    })

@app.route('/game/move/<int:game_id>', methods=['POST'])
@login_required
def game_move(game_id):
    game = Game.query.get_or_404(game_id)
    if game.state != 'playing':
        return jsonify({'error': 'game not active'})
    player_num = 1 if current_user.id == game.player1_id else 2
    if player_num != game.current_turn:
        return jsonify({'error': 'not your turn'})
    # Check timer expiry
    if game.time_per_move > 0 and game.move_started_at:
        elapsed = (datetime.utcnow() - game.move_started_at).total_seconds()
        if elapsed > game.time_per_move * 60:
            return jsonify({'error': 'timeout', 'loser': player_num})

    data = request.get_json()
    fr, fc = data['from_row'], data['from_col']
    tr, tc = data['to_row'], data['to_col']
    dama = DamaGame.deserialize(game.board_state)
    success, status = dama.make_move(fr, fc, tr, tc)
    if not success:
        return jsonify({'error': status})
    winner = dama.check_winner()
    if winner != 0:
        game.state = 'finished'
        game.finished_at = datetime.utcnow()
        game.winner_id = game.player1_id if winner == 1 else game.player2_id
        loser = User.query.get(game.player1_id if winner == 2 else game.player2_id)
        winner_user = User.query.get(game.winner_id)
        commission = round(game.bet_amount * COMMISSION_RATE, 2)
        winner_share = round(game.bet_amount - commission, 2)
        loser.balance -= game.bet_amount
        winner_user.balance += winner_share
        t_lose = Transaction(user_id=loser.id, amount=-game.bet_amount, type='game_loss',
                           description=f'Lost game #{game.id}')
        t_win = Transaction(user_id=winner_user.id, amount=winner_share, type='game_win',
                          description=f'Won game #{game.id}')
        t_commission = Transaction(user_id=1, amount=commission, type='commission',
                                 description=f'Commission from game #{game.id}')
        db.session.add(t_lose)
        db.session.add(t_win)
        db.session.add(t_commission)
        db.session.commit()
    if status == "multi_capture":
        game.board_state = dama.serialize()
        db.session.commit()
        return jsonify({'status': 'multi_capture', 'board': dama.board, 'must_capture_pos': dama.must_capture_pos})
    game.board_state = dama.serialize()
    game.current_turn = 3 - game.current_turn
    game.move_started_at = datetime.utcnow()
    db.session.commit()
    if winner != 0:
        return jsonify({'status': 'won', 'winner': winner})
    return jsonify({'status': 'ok', 'board': dama.board, 'current_turn': game.current_turn})

@app.route('/game/timeout/<int:game_id>')
@login_required
def game_timeout(game_id):
    game = Game.query.get_or_404(game_id)
    if game.state != 'playing':
        return jsonify({'error': 'game not active'})
    if game.time_per_move <= 0 or not game.move_started_at:
        return jsonify({'error': 'no timer'})
    elapsed = (datetime.utcnow() - game.move_started_at).total_seconds()
    if elapsed <= game.time_per_move * 60:
        return jsonify({'error': 'not expired'})
    loser_num = 1 if current_user.id == game.player1_id else 2
    winner_num = 3 - loser_num
    game.state = 'finished'
    game.finished_at = datetime.utcnow()
    game.winner_id = game.player1_id if winner_num == 1 else game.player2_id
    loser = User.query.get(game.player1_id if loser_num == 1 else game.player2_id)
    winner_user = User.query.get(game.winner_id)
    commission = round(game.bet_amount * COMMISSION_RATE, 2)
    winner_share = round(game.bet_amount - commission, 2)
    loser.balance -= game.bet_amount
    winner_user.balance += winner_share
    t_lose = Transaction(user_id=loser.id, amount=-game.bet_amount, type='game_loss',
                       description=f'Timeout game #{game.id}')
    t_win = Transaction(user_id=winner_user.id, amount=winner_share, type='game_win',
                      description=f'Won by timeout game #{game.id}')
    t_commission = Transaction(user_id=1, amount=commission, type='commission',
                             description=f'Commission from game #{game.id}')
    db.session.add(t_lose)
    db.session.add(t_win)
    db.session.add(t_commission)
    db.session.commit()
    return jsonify({'status': 'timeout', 'winner': winner_num, 'loser': loser_num})

@app.route('/game/cancel/<int:game_id>')
@login_required
def cancel_game(game_id):
    game = Game.query.get_or_404(game_id)
    if game.player1_id != current_user.id:
        flash('Not your game')
        return redirect(url_for('dashboard'))
    if game.state != 'waiting':
        flash('Cannot cancel started game')
        return redirect(url_for('dashboard'))
    db.session.delete(game)
    db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/games/available')
@login_required
def available_games():
    games = Game.query.filter_by(state='waiting').filter(Game.player1_id != current_user.id).all()
    creators = {g.player1_id: User.query.get(g.player1_id).username for g in games}
    return render_template('available_games.html', games=games, creators=creators)

@app.route('/history')
@login_required
def history():
    games = Game.query.filter(
        db.or_(Game.player1_id == current_user.id, Game.player2_id == current_user.id),
        Game.state == 'finished'
    ).order_by(Game.finished_at.desc()).all()
    transactions = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.created_at.desc()).limit(20).all()
    return render_template('history.html', games=games, transactions=transactions)

@app.route('/admin')
@login_required
def admin():
    if not current_user.is_admin:
        flash('Access denied')
        return redirect(url_for('dashboard'))
    users = User.query.all()
    games = Game.query.order_by(Game.created_at.desc()).limit(50).all()
    transactions = Transaction.query.order_by(Transaction.created_at.desc()).limit(50).all()
    pending_deposits = Transaction.query.filter_by(type='deposit', status='pending').order_by(Transaction.created_at.desc()).all()
    pending_withdrawals = Transaction.query.filter_by(type='withdrawal', status='pending').order_by(Transaction.created_at.desc()).all()
    stats = {
        'total_users': User.query.count(),
        'total_games': Game.query.count(),
        'total_deposits': db.session.query(db.func.sum(Transaction.amount)).filter_by(type='deposit', status='completed').scalar() or 0,
        'total_commission': db.session.query(db.func.sum(Transaction.amount)).filter_by(type='commission').scalar() or 0,
        'total_balance': db.session.query(db.func.sum(User.balance)).scalar() or 0
    }
    return render_template('admin.html', users=users, games=games, transactions=transactions, pending_deposits=pending_deposits, pending_withdrawals=pending_withdrawals, stats=stats)

@app.route('/admin/confirm_deposit/<int:txn_id>')
@login_required
def admin_confirm_deposit(txn_id):
    if not current_user.is_admin:
        return redirect(url_for('admin'))
    txn = Transaction.query.get_or_404(txn_id)
    if txn.type != 'deposit' or txn.status != 'pending':
        flash('Invalid transaction')
        return redirect(url_for('admin'))
    txn.status = 'completed'
    user = User.query.get(txn.user_id)
    user.balance += txn.amount
    txn.description = f'Deposit confirmed - DH {txn.amount:.2f}'
    db.session.commit()
    flash(f'Deposit DH {txn.amount:.2f} confirmed for {user.username}')
    return redirect(url_for('admin'))

@app.route('/admin/reject_deposit/<int:txn_id>')
@login_required
def admin_reject_deposit(txn_id):
    if not current_user.is_admin:
        return redirect(url_for('admin'))
    txn = Transaction.query.get_or_404(txn_id)
    if txn.type != 'deposit' or txn.status != 'pending':
        flash('Invalid transaction')
        return redirect(url_for('admin'))
    txn.status = 'rejected'
    txn.description = f'Deposit rejected - DH {txn.amount:.2f}'
    db.session.commit()
    flash(f'Deposit DH {txn.amount:.2f} rejected')
    return redirect(url_for('admin'))

@app.route('/admin/confirm_withdrawal/<int:txn_id>')
@login_required
def admin_confirm_withdrawal(txn_id):
    if not current_user.is_admin:
        return redirect(url_for('admin'))
    txn = Transaction.query.get_or_404(txn_id)
    if txn.type != 'withdrawal' or txn.status != 'pending':
        flash('Invalid transaction')
        return redirect(url_for('admin'))
    user = User.query.get(txn.user_id)
    if user.balance < abs(txn.amount):
        flash('Insufficient balance for this withdrawal')
        return redirect(url_for('admin'))
    txn.status = 'completed'
    user.balance += txn.amount  # txn.amount is negative
    txn.description = f'Withdrawal confirmed to RIB: {user.rib}'
    db.session.commit()
    flash(f'Withdrawal of DH {abs(txn.amount):.2f} confirmed for {user.username}')
    return redirect(url_for('admin'))

@app.route('/admin/reject_withdrawal/<int:txn_id>')
@login_required
def admin_reject_withdrawal(txn_id):
    if not current_user.is_admin:
        return redirect(url_for('admin'))
    txn = Transaction.query.get_or_404(txn_id)
    if txn.type != 'withdrawal' or txn.status != 'pending':
        flash('Invalid transaction')
        return redirect(url_for('admin'))
    txn.status = 'rejected'
    txn.description = f'Withdrawal rejected - DH {abs(txn.amount):.2f}'
    db.session.commit()
    flash(f'Withdrawal of DH {abs(txn.amount):.2f} rejected')
    return redirect(url_for('admin'))

@app.route('/admin/delete_user/<int:user_id>')
@login_required
def admin_delete_user(user_id):
    if not current_user.is_admin:
        return jsonify({'error': 'access denied'})
    user = User.query.get_or_404(user_id)
    if user.is_admin:
        return jsonify({'error': 'cannot delete admin'})
    Game.query.filter(db.or_(Game.player1_id == user_id, Game.player2_id == user_id)).delete()
    Transaction.query.filter_by(user_id=user_id).delete()
    db.session.delete(user)
    db.session.commit()
    return redirect(url_for('admin'))

@app.route('/admin/adjust_balance/<int:user_id>', methods=['POST'])
@login_required
def admin_adjust_balance(user_id):
    if not current_user.is_admin:
        return jsonify({'error': 'access denied'})
    user = User.query.get_or_404(user_id)
    amount = float(request.form['amount'])
    user.balance += amount
    t = Transaction(user_id=user_id, amount=amount, type='adjustment',
                   description=f'Admin adjustment by {current_user.username}')
    db.session.add(t)
    db.session.commit()
    return redirect(url_for('admin'))

@app.route('/admin/delete_game/<int:game_id>')
@login_required
def admin_delete_game(game_id):
    if not current_user.is_admin:
        return jsonify({'error': 'access denied'})
    game = Game.query.get_or_404(game_id)
    db.session.delete(game)
    db.session.commit()
    return redirect(url_for('admin'))

if __name__ == '__main__':
    app.run(debug=not os.environ.get('VERCEL'), host='0.0.0.0', port=5000)
