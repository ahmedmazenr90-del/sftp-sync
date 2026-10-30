"""Readable UI labels; IDs and UTC audit values remain unchanged in storage."""
import datetime as dt
import json


def server_label(server):
    return server.get('name','').strip() or server.get('host','Server')


def server_choices(servers):
    choices={}
    for server in servers:
        base=server_label(server)
        label=base; number=2
        while label in choices:
            label=f'{base} ({number})'; number+=1
        choices[label]=server['id']
    return choices


def job_label(job):
    return job.get('name','').strip() or f"{job.get('direction','Transfer').title()}: {job.get('remote','folder')}"


def local_time(value, timezone=None):
    try:
        return dt.datetime.fromisoformat(value.replace('Z','+00:00')).astimezone(timezone).strftime('%d-%b-%Y %I:%M:%S %p')
    except (ValueError,TypeError,AttributeError):
        return str(value or '')


def history_display(row,jobs,timezone=None):
    ident=row.get('job','')
    label='System' if ident=='system' else job_label(jobs[ident]) if ident in jobs else 'Removed job'
    detail=row.get('detail','')
    try:
        data=json.loads(detail)
        if isinstance(data,dict) and 'source' in data and 'target' in data:
            action={'move':'Moved','copy':'Copied','mirror':'Copied'}.get(data.get('mode'),'Transferred')
            detail=f"{action}: {data['source']} → {data['target']}"
        elif isinstance(data,dict) and 'backup' in data:
            detail=f"Backed up: {data.get('source','File')} → {data['backup']}"
        elif isinstance(data,dict) and 'trash' in data:
            detail=f"{data.get('path','File')} → {data['trash']}"
    except (ValueError,TypeError):
        pass
    return {'at':local_time(row.get('at',''),timezone),'job':label,
            'event':row.get('event','').replace('_',' ').capitalize(),'detail':detail}
