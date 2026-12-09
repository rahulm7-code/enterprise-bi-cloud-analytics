"""Durable audit operations on a dedicated target connection, never the business transaction."""
from .quality import require_target


def error_text(error):
    # Limit to SQL Server NVARCHAR(4000) UTF-16 code units, without split surrogate pairs.
    return str(error).encode('utf-16-le', errors='replace')[:8000].decode('utf-16-le', errors='ignore')


class Audit:
    def __init__(self, connection):
        if connection.autocommit:
            raise ValueError('Audit requires its own explicit transaction connection.')
        require_target(connection)
        self.connection = connection

    def _write(self, sql, params=(), *, rows=None, output=False):
        cursor = self.connection.cursor()
        try:
            if rows is None:
                cursor.execute(sql, *params)
                result = cursor.fetchone() if output else None
                if output and result is None:
                    raise RuntimeError('Audit state transition did not affect a RUNNING row.')
            else:
                if rows:
                    cursor.executemany(sql, rows)
                result = None
            self.connection.commit()
            return result[0] if output else None
        except BaseException:
            self.connection.rollback()
            raise
        finally:
            cursor.close()

    def start_run(self):
        return self._write("INSERT audit.etl_run(load_mode) OUTPUT INSERTED.run_id VALUES ('FULL');", output=True)

    def start_incremental(self, start, end):
        if start >= end:
            raise ValueError("Invalid incremental bounds.")
        return self._write("INSERT audit.etl_run(load_mode,batch_start,batch_end) OUTPUT INSERTED.run_id VALUES ('INCREMENTAL',?,?);", (start,end), output=True)

    def start_task(self, run_id, stage, entity="FULL_SNAPSHOT"):
        return self._write("""INSERT audit.etl_task(run_id,stage_name,entity_name)
            OUTPUT INSERTED.task_id VALUES (?,?,?);""", (run_id, stage, entity), output=True)

    def finish_task(self, task_id, status, *, extracted=None, loaded=None, rejected=None, error=None):
        if status not in ('SUCCEEDED', 'FAILED'):
            raise ValueError('Unsupported task status.')
        self._write("""UPDATE audit.etl_task SET status=?, ended_at_utc=SYSUTCDATETIME(),
            extracted_count=?,loaded_count=?,rejected_count=?,error_message=?
            OUTPUT INSERTED.task_id WHERE task_id=? AND status='RUNNING';""",
            (status, extracted, loaded, rejected, error_text(error) if error is not None else None, task_id), output=True)

    def finish_run(self, run_id, status, error=None):
        if status not in ('SUCCEEDED', 'FAILED'):
            raise ValueError('Unsupported run status.')
        self._write("""UPDATE audit.etl_run SET status=?, ended_at_utc=SYSUTCDATETIME(),error_message=?
            OUTPUT INSERTED.run_id WHERE run_id=? AND status='RUNNING';""",
            (status, error_text(error) if error is not None else None, run_id), output=True)

    def findings(self, run_id, result):
        rows = [(run_id, f.rule_id, f.source_entity, f.business_key, f.severity,
                 f.observed_detail, f.disposition) for f in result.findings]
        self._write("""INSERT dq.data_quality_issue(run_id,rule_id,source_entity,business_key,severity,observed_detail,disposition)
            VALUES (?,?,?,?,?,?,?);""", rows=rows)

    def reconciliations(self, run_id, scope, comparisons):
        rows = [(run_id, scope, name, left, right) for name,left,right in comparisons]
        self._write("""INSERT dq.reconciliation_result(run_id,comparison_scope,metric_name,source_value,target_value)
            VALUES (?,?,?,?,?);""", rows=rows)
