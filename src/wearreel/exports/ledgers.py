"""Generate auditable ordinary exports from a single shelf generation."""
import csv
import io

from .contracts import DeliveryRow


def rows(receipts,acknowledged):
    return [DeliveryRow(name,receipt['reel'],receipt['mount'],receipt['recipient'],receipt['purpose'],
                        len(receipt['pieces']),len(receipt['reading']['values']),name in acknowledged,receipt['digest'])
            for name,receipt in sorted(receipts.items())]


def as_csv(deliveries):
    output=io.StringIO(newline='')
    writer=csv.writer(output,lineterminator='\n')
    writer.writerow(('receipt','reel','mount','recipient','purpose','pieces','cells','acknowledged','digest'))
    for row in deliveries:
        writer.writerow((row.identifier,row.reel,row.mount,row.recipient,row.purpose,row.pieces,
                         row.cells,int(row.acknowledged),row.digest))
    return output.getvalue()


def recipient_status(deliveries):
    stats={}
    for item in deliveries:
        series=stats.setdefault(item.recipient,{'windows':0,'accepted':0,'samples':0,'reels':set()})
        series['windows']+=1
        series['accepted']+=item.acknowledged
        series['samples']+=item.cells
        series['reels'].add(item.reel)
    return [{'recipient':name,**row,'reels':sorted(row['reels'])} for name,row in sorted(stats.items())]
