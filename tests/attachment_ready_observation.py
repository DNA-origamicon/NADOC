"""Test-only native pipe observations; no messages or execution are changed."""
import json
import os
from pathlib import Path
from time import perf_counter_ns, time_ns


class ObservedConnection:
    def __init__(self, connection, output):
        self.connection = connection
        self.output = Path(output)
        self.nanoparticle_id = None

    def __getattr__(self, name):
        return getattr(self.connection, name)

    def recv(self):
        message = self.connection.recv()
        if isinstance(message, tuple) and message[0] == 'prepare':
            self.nanoparticle_id = message[4]
        return message

    def send(self, message):
        observed = message == 'ready' or (isinstance(message, tuple)
            and message[0] in {'prepared', 'preparation-failed'})
        started = time_ns() if observed else None
        result = self.connection.send(message)
        if observed:
            completed, monotonic = time_ns(), perf_counter_ns()
            row = {'kind': message if isinstance(message, str) else message[0],
                   'processId': os.getpid(), 'nanoparticleId': self.nanoparticle_id,
                   'sendStartedUnixMs': started / 1e6,
                   'sendCompletedUnixMs': completed / 1e6,
                   'completedMonotonicNs': monotonic}
            if isinstance(message, tuple):
                row['preparationToken'] = message[1]
                row['geometryPrepared'] = message[2] if message[0] == 'prepared' else False
                row['error'] = message[3] if message[0] == 'prepared' else message[2]
            # One append per native ready/prepared event, after forwarding it.
            # The benchmark inventory owns this evidence file; no model data.
            try:
                with self.output.open('a') as stream:
                    stream.write(json.dumps(row, separators=(',', ':')) + '\n')
            except OSError as error:
                # A missing marker fails qualification after native completion;
                # it must never turn a working native worker into a failed one.
                print(f'Attachment readiness observation unavailable: {error}', flush=True)
        return result


def observe_connection(connection):
    output = os.environ.get('NADOC_ATTACHMENT_READINESS_REPORT')
    return ObservedConnection(connection, output) if output else connection
