"""Mount control and physical reader-side probes."""
from wearreel.catalogue.service import count,object_of

from .transport import insertion,read_nominal,tape


def mount_record(raw,reel):
    return insertion(raw,reel).record()


def mount_status(reel,mounted):
    cells=tape(reel,mounted)
    head=next((i for i,x in enumerate(cells) if x),len(cells))
    tail=next((i for i,x in enumerate(reversed(cells)) if x),len(cells))
    return {'reel':reel['reel'],'mount':mounted['id'],'size':len(cells),'orientation':mounted['orientation'],
            'leading_blank':head,'trailing_blank':tail,'image_cells':len(cells)-head-tail}


def reader_slice(reel,mounted,raw):
    object_of(raw,('start','end'))
    contents=tape(reel,mounted)
    lo=count(raw['start'],'physical start',0,len(contents))
    hi=count(raw['end'],'physical end',lo,len(contents))
    sample=contents[lo:hi]
    return {'mount':mounted['id'],'physical':[lo,hi],'values':sample,
            'nonzero':sum(v!=0 for v in sample),'sum_gray':sum(sample)}


def print_support(reel,mounted):
    data=tape(reel,mounted)
    runs=[]
    start=None
    for position,level in enumerate(data):
        if level and start is None:
            start=position
        if not level and start is not None:
            runs.append([start,position])
            start=None
    if start is not None:
        runs.append([start,len(data)])
    return {'reel':reel['reel'],'mount':mounted['id'],'physical_extent':len(data),'image_bands':runs}


def exposure_scan(reel, mounted):
    """Measure physical runs where the camera sees a blank or an exposure."""
    cells = tape(reel, mounted)
    rows = []
    left = 0
    while left < len(cells):
        blank = cells[left] == 0
        right = left + 1
        while right < len(cells) and (cells[right] == 0) == blank:
            right += 1
        rows.append({'blank': blank, 'physical': [left, right], 'sum': sum(cells[left:right])})
        left = right
    return {'id': mounted['id'], 'station': mounted['station'], 'runs': rows}


def station_check(reel, mounted, payload):
    object_of(payload, ('observations',))
    observations = payload['observations']
    cells = tape(reel, mounted)
    if not isinstance(observations, list) or not 1 <= len(observations) <= 128:
        raise ValueError('station check requires 1 to 128 recorded readings')
    seen = set()
    differences = []
    for submitted in observations:
        object_of(submitted, ('position', 'gray'))
        at = count(submitted['position'], 'physical cell', 0, len(cells)-1)
        expected = count(submitted['gray'], 'observed gray', 0, 255)
        if at in seen:
            raise ValueError('station observations must have distinct positions')
        seen.add(at)
        if expected != cells[at]:
            differences.append({'position': at, 'station_gray': expected, 'loaded_gray': cells[at]})
    return {
        'mount': mounted['id'],
        'sampled': len(seen),
        'differences': sorted(differences, key=lambda row: row['position']),
    }


def photometer(reel, mounted, request):
    object_of(request, ('start', 'end', 'width'))
    actual = tape(reel, mounted)
    start = count(request['start'], 'start', 0, len(actual) - 1)
    end = count(request['end'], 'end', start + 1, len(actual))
    width = count(request['width'], 'bin width', 1, 128)
    blocks = []
    for left in range(start, end, width):
        right = min(left + width, end)
        values = actual[left:right]
        nonblank = [value for value in values if value]
        blocks.append({
            'physical': [left, right],
            'blank_count': len(values) - len(nonblank),
            'range': [min(nonblank), max(nonblank)] if nonblank else None,
            'gray_mean': [sum(nonblank), len(nonblank)] if nonblank else None,
        })
    return {'mount': mounted['id'], 'bins': blocks}


def head_calibration(reel, mounted, raw):
    object_of(raw, ('minimum_blank', 'required_exposures'))
    minimum = count(raw['minimum_blank'], 'required blanks', 0, len(reel['cells']))
    required = count(raw['required_exposures'], 'required exposures', 1, len(reel['cells']))
    runs = exposure_scan(reel, mounted)['runs']
    front = runs[0]['physical'][1] if runs and runs[0]['blank'] else 0
    count_exposed = sum(run['physical'][1] - run['physical'][0] for run in runs if not run['blank'])
    return {
        'mount': mounted['id'], 'blank_lead': front, 'exposed_cells': count_exposed,
        'blank_target_met': front >= minimum, 'exposure_target_met': count_exposed >= required,
    }


def lamp_range(reel, mounted):
    contents = tape(reel, mounted)
    active = [(i, value) for i, value in enumerate(contents) if value]
    low = min((value for _, value in active), default=None)
    high = max((value for _, value in active), default=None)
    return {
        'mount': mounted['id'], 'darkest': low, 'lightest': high,
        'first_darkest': next((i for i,value in active if value == low), None),
        'first_lightest': next((i for i,value in active if value == high), None),
        'active_cells': len(active),
    }
