"""Add durable outbox claims and receiver idempotency."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

NAMING = {"uq": "uq_%(table_name)s_%(column_0_name)s"}


def upgrade():
    case_unique = next(
        constraint['name'] or 'uq_outbox_case_id'
        for constraint in sa.inspect(op.get_bind()).get_unique_constraints('outbox')
        if constraint['column_names'] == ['case_id']
    )
    with op.batch_alter_table('outbox', naming_convention=NAMING) as batch:
        batch.alter_column('action', new_column_name='action_type', existing_type=sa.String(80))
        batch.drop_constraint(case_unique, type_='unique')
        batch.add_column(sa.Column('idempotency_key', sa.String(200), nullable=True))
        batch.add_column(sa.Column('approval_id', sa.String(36), nullable=True))
        batch.add_column(sa.Column('attempts', sa.Integer(), nullable=True))
        batch.add_column(sa.Column('next_attempt_at', sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column('lease_until', sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column('last_error', sa.String(80), nullable=True))
        batch.add_column(sa.Column('created_at', sa.DateTime(timezone=True), nullable=True))
    op.execute(sa.text("UPDATE outbox SET idempotency_key = case_id || ':' || action_type, attempts = 0, created_at = CURRENT_TIMESTAMP"))
    with op.batch_alter_table('outbox') as batch:
        batch.alter_column('idempotency_key', existing_type=sa.String(200), nullable=False)
        batch.alter_column('attempts', existing_type=sa.Integer(), nullable=False)
        batch.alter_column('created_at', existing_type=sa.DateTime(timezone=True), nullable=False)
        batch.create_unique_constraint('uq_outbox_idempotency_key', ['idempotency_key'])
        batch.create_index('ix_outbox_status_next_attempt_at', ['status', 'next_attempt_at'])
    with op.batch_alter_table('mock_receipt') as batch:
        batch.add_column(sa.Column('idempotency_key', sa.String(200), nullable=True))
    op.execute(sa.text('UPDATE mock_receipt SET idempotency_key = (SELECT idempotency_key FROM outbox WHERE outbox.id = mock_receipt.outbox_id)'))
    with op.batch_alter_table('mock_receipt') as batch:
        batch.alter_column('idempotency_key', existing_type=sa.String(200), nullable=False)
        batch.create_unique_constraint('uq_mock_receipt_idempotency_key', ['idempotency_key'])


def downgrade():
    with op.batch_alter_table('mock_receipt') as batch:
        batch.drop_constraint('uq_mock_receipt_idempotency_key', type_='unique')
        batch.drop_column('idempotency_key')
    with op.batch_alter_table('outbox') as batch:
        batch.drop_index('ix_outbox_status_next_attempt_at')
        batch.drop_constraint('uq_outbox_idempotency_key', type_='unique')
        for name in ('created_at', 'last_error', 'lease_until', 'next_attempt_at', 'attempts', 'approval_id', 'idempotency_key'):
            batch.drop_column(name)
        batch.alter_column('action_type', new_column_name='action', existing_type=sa.String(80))
        batch.create_unique_constraint('uq_outbox_case_id', ['case_id'])
