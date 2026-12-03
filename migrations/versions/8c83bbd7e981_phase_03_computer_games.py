"""Phase 03 computer game metadata and analysis cache."""
from alembic import op
import sqlalchemy as sa

revision = '8c83bbd7e981'
down_revision = 'd0c676f7dace'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('local_games') as batch:
        batch.add_column(sa.Column('mode', sa.String(12), nullable=False, server_default='local'))
        batch.add_column(sa.Column('ai_engine', sa.String(16)))
        batch.add_column(sa.Column('ai_level', sa.String(16)))
        batch.add_column(sa.Column('player_color', sa.String(5)))
        batch.add_column(sa.Column('analysis_json', sa.Text()))


def downgrade():
    with op.batch_alter_table('local_games') as batch:
        batch.drop_column('analysis_json')
        batch.drop_column('player_color')
        batch.drop_column('ai_level')
        batch.drop_column('ai_engine')
        batch.drop_column('mode')
