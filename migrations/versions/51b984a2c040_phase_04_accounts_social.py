"""Phase 04 accounts, social features and durable game ownership."""
from alembic import op
import sqlalchemy as sa

revision = '51b984a2c040'
down_revision = '8c83bbd7e981'
branch_labels = None
depends_on = None

def upgrade():
    with op.batch_alter_table('users') as batch:
        batch.add_column(sa.Column('display_name', sa.String(60)))
        batch.add_column(sa.Column('bio', sa.String(500)))
        batch.add_column(sa.Column('avatar_data', sa.LargeBinary()))
        batch.add_column(sa.Column('avatar_mime', sa.String(16)))
        batch.add_column(sa.Column('discoverable', sa.Boolean(), nullable=False, server_default=sa.true()))
        batch.add_column(sa.Column('public_history', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.add_column(sa.Column('allow_friend_requests', sa.Boolean(), nullable=False, server_default=sa.true()))
        batch.add_column(sa.Column('is_enabled', sa.Boolean(), nullable=False, server_default=sa.true()))
        batch.add_column(sa.Column('last_seen_at', sa.DateTime(timezone=True)))
        batch.add_column(sa.Column('language',sa.String(2),nullable=False,server_default='ar'))
        batch.add_column(sa.Column('theme',sa.String(16),nullable=False,server_default='luxury'))
        batch.add_column(sa.Column('appearance',sa.String(5),nullable=False,server_default='dark'))
        batch.add_column(sa.Column('reduced_motion',sa.Boolean(),nullable=False,server_default=sa.false()))
    with op.batch_alter_table('local_games') as batch:
        batch.add_column(sa.Column('owner_user_id', sa.Integer()))
        batch.create_foreign_key('fk_local_games_owner_user_id_users', 'users', ['owner_user_id'], ['id'], ondelete='SET NULL')
        batch.create_index('ix_local_games_owner_user_id', ['owner_user_id'])
    op.create_table('password_resets', sa.Column('id',sa.Integer(),primary_key=True), sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),sa.Column('token_hash',sa.String(64),unique=True,nullable=False),sa.Column('expires_at',sa.DateTime(timezone=True),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False))
    op.create_index('ix_password_resets_user_id','password_resets',['user_id'])
    op.create_table('friend_requests',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('sender_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),sa.Column('receiver_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),sa.Column('status',sa.String(12),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False),sa.Column('updated_at',sa.DateTime(timezone=True),nullable=False),sa.CheckConstraint('sender_id != receiver_id',name='ck_friend_requests_different_users'),sa.UniqueConstraint('sender_id','receiver_id',name='uq_friend_direction'))
    op.create_index('ix_friend_requests_sender_id','friend_requests',['sender_id'])
    op.create_index('ix_friend_requests_receiver_id','friend_requests',['receiver_id'])
    op.create_table('user_blocks',sa.Column('blocker_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),primary_key=True),sa.Column('blocked_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),primary_key=True),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False))
    op.create_table('notifications',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),sa.Column('actor_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='SET NULL')),sa.Column('kind',sa.String(32),nullable=False),sa.Column('message_key',sa.String(64),nullable=False),sa.Column('is_read',sa.Boolean(),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False))
    op.create_index('ix_notifications_user_id','notifications',['user_id'])
    op.create_table('user_reports',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('reporter_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),sa.Column('reported_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),sa.Column('reason',sa.String(500),nullable=False),sa.Column('status',sa.String(16),nullable=False,server_default='open'),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False))
    op.create_index('ix_user_reports_reporter_id','user_reports',['reporter_id'])
    op.create_index('ix_user_reports_reported_id','user_reports',['reported_id'])

def downgrade():
    op.drop_table('user_reports')
    op.drop_table('notifications')
    op.drop_table('user_blocks')
    op.drop_table('friend_requests')
    op.drop_table('password_resets')
    with op.batch_alter_table('local_games') as batch:
        batch.drop_index('ix_local_games_owner_user_id')
        batch.drop_constraint('fk_local_games_owner_user_id_users',type_='foreignkey')
        batch.drop_column('owner_user_id')
    with op.batch_alter_table('users') as batch:
        for name in ('reduced_motion','appearance','theme','language','last_seen_at','is_enabled','allow_friend_requests','public_history','discoverable','avatar_mime','avatar_data','bio','display_name'):
            batch.drop_column(name)
