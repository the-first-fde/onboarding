"""Add datapack import and normalized records."""
from alembic import op
import sqlalchemy as sa

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('datapack_import',
        sa.Column('id', sa.String(36), primary_key=True),
        *[sa.Column(name, sa.String(length), nullable=False) for name, length in [('tenant_id', 80), ('pack_id', 80), ('source_ref', 80), ('kind', 80), ('version', 40)]],
        sa.Column('content_hash', sa.String(64), nullable=True),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('row_count', sa.Integer, nullable=False),
        sa.Column('accepted_count', sa.Integer, nullable=False),
        sa.Column('error_counts', sa.JSON, nullable=False),
        sa.Column('errors', sa.JSON, nullable=False),
        sa.Column('actor', sa.String(80), nullable=False),
        sa.Column('imported_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('tenant_id', 'source_ref', 'version', 'content_hash', name='uq_datapack_import_content'))
    op.create_index('uq_datapack_import_accepted', 'datapack_import',
        ['tenant_id', 'source_ref', 'version'], unique=True,
        sqlite_where=sa.text("status = 'ACCEPTED'"),
        postgresql_where=sa.text("status = 'ACCEPTED'"))
    op.create_table('datapack_record',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('tenant_id', sa.String(80), nullable=False),
        sa.Column('import_id', sa.String(36), sa.ForeignKey('datapack_import.id'), nullable=False),
        sa.Column('record_key', sa.String(80), nullable=False),
        sa.Column('payload', sa.JSON, nullable=False),
        sa.UniqueConstraint('import_id', 'record_key', name='uq_datapack_record_key'))


def downgrade():
    op.drop_table('datapack_record')
    op.drop_table('datapack_import')
