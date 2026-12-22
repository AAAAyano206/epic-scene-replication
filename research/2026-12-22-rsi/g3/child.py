def choose(available):
    if 'load' in available:
        return 'load'
    if 'held' in available:
        return 'held'
    if 'rear' in available:
        return 'rear'
    if 'damage' in available:
        return 'damage'
    return None
