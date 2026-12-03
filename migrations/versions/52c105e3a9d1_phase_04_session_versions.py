"""Invalidate existing sessions when a password changes."""
from alembic import op
import sqlalchemy as sa
revision='52c105e3a9d1'
down_revision='51b984a2c040'
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table('users') as batch:
        batch.add_column(sa.Column('auth_version',sa.Integer(),nullable=False,server_default='0'))

def downgrade():
    with op.batch_alter_table('users') as batch:
        batch.drop_column('auth_version')
