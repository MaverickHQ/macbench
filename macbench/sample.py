"""Independent ordering check for the two portable recorded responses."""
import sys
from .profiles import load
from .adapters import Adapter

ITEMS=((1,2012),(2,1997),(3,2012))
PROMPT='Return the IDs in ascending release year, retaining input order for ties.'

def grade(answer):
    expected=[item[0] for item in sorted(ITEMS,key=lambda item:item[1])]
    return isinstance(answer,list) and all(type(i) is int for i in answer) and answer==expected

def replay(path):
    profile=load(path)
    if profile['engine']['id']!='replay':
        raise ValueError('offline replay only')
    return 'accepted' if grade(Adapter(profile).execute()['solution']) else 'rejected'

if __name__=='__main__':
    for path in sys.argv[1:]:
        print(path,replay(path))
