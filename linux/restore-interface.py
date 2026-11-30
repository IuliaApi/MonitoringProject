#!/usr/bin/env python3
"""Root-owned independent restore helper; refuse replacement interfaces."""
import json
import subprocess
import sys


def restore(name, index, mac):
    links = json.loads(subprocess.check_output(['ip', '-j', 'link', 'show'], text=True))
    match = next((link for link in links if link['ifindex'] == int(index)
                  and link['address'] == mac and link['ifname'] == name), None)
    if match is None:
        raise RuntimeError('Interface identity changed; refusing to toggle a replacement. Restore manually.')
    subprocess.run(['ip', 'link', 'set', 'dev', name, 'up'], check=True)


if __name__ == '__main__':
    restore(*sys.argv[1:])
