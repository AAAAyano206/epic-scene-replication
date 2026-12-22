def choose(available):
    if 'load' in available:
        return 'load'
    if 'rear' in available:
        return 'rear'
    if 'held' in available:
        return 'held'
    if 'damage' in available:
        return 'damage'
    return None
