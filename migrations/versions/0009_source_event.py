"""Add source identities and events."""
from alembic import op
import sqlalchemy as sa

revision = '0009'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('source_identity',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('tenant_id', sa.String(80), nullable=False),
        sa.Column('source_system', sa.String(20), nullable=False),
        sa.Column('source_id', sa.String(80), nullable=False),
        sa.Column('canonical_id', sa.String(36), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('tenant_id', 'source_system', 'source_id', name='uq_source_identity_key'))
    op.create_index('ix_source_identity_tenant_id_canonical_id', 'source_identity', ['tenant_id', 'canonical_id'])
    op.create_table('canonical_event',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('tenant_id', sa.String(80), nullable=False),
        sa.Column('canonical_subject_id', sa.String(36), nullable=False),
        sa.Column('event_type', sa.String(40), nullable=False),
        sa.Column('occurred_on', sa.Date(), nullable=True),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('review_reason', sa.String(40), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False))
    op.create_index('ix_canonical_event_subject_type_date', 'canonical_event', ['tenant_id', 'canonical_subject_id', 'event_type', 'occurred_on'])
    op.create_table('source_event',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('tenant_id', sa.String(80), nullable=False),
        sa.Column('source_system', sa.String(20), nullable=False),
        sa.Column('source_event_id', sa.String(80), nullable=False),
        sa.Column('event_type', sa.String(40), nullable=False),
        sa.Column('subject_source_id', sa.String(80), nullable=False),
        sa.Column('channel_ref', sa.String(80), nullable=True),
        sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('observed_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('source_ref', sa.String(80), nullable=False),
        sa.Column('payload_hash', sa.String(64), nullable=False),
        sa.Column('canonical_event_id', sa.String(36), sa.ForeignKey('canonical_event.id'), nullable=False),
        sa.Column('recorded_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('tenant_id', 'source_system', 'source_event_id', name='uq_source_event_key'))
    op.create_table('source_event_alias',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('tenant_id', sa.String(80), nullable=False),
        sa.Column('source_system', sa.String(20), nullable=False),
        sa.Column('source_event_id', sa.String(80), nullable=False),
        sa.Column('canonical_event_id', sa.String(36), sa.ForeignKey('canonical_event.id'), nullable=False),
        sa.UniqueConstraint('tenant_id', 'source_system', 'source_event_id', name='uq_source_event_alias_key'))


def downgrade():
    op.drop_table('source_event_alias')
    op.drop_table('source_event')
    op.drop_table('canonical_event')
    op.drop_table('source_identity')
