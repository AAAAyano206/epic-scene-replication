"""Post-hoc G3 ranking audit. Never writes a policy or accesses holdout G3 video."""
import json
from statistics import mean
from evolve import D, score, dump, digest


def trial(earlier, recent, weights):
    update = [round(min(4., w * (1 + mean(r['features'][i] for r in recent)/2)), 5)
              for i, w in enumerate(weights)]
    costs = score(earlier + recent, update)
    return dict(weights=update, scores=costs, ranking=sorted(costs, key=costs.get),
                observations=[r['run'] for r in recent])


def main():
    record = json.loads((D/'g3/search.json').read_text())
    baseline = json.loads((D/'g2/search.json').read_text())
    old = baseline['rows']
    assert record['rows'][:len(old)] == old
    recent = record['rows'][len(old):]
    unique = {}
    for row in recent:
        stage, name = row['run'].split('/')
        assert stage == 'g2'
        assert digest(D/stage/'outputs'/(name+'.mp4')) == row['hash']
        if row['hash'] in unique:
            other = unique[row['hash']]
            assert all(other[key] == row[key] for key in ('mode', 'features'))
        unique[row['hash']] = row
    assert len(recent) == 4 and len(unique) == 2
    def replay(obs):
        return trial(old, obs, baseline['weights'])
    tests = {'executed': replay(recent), 'distinct': replay(list(unique.values()))}
    assert all(tests['executed'][k] == record[k] for k in ('weights', 'scores', 'ranking'))
    for r in unique.values():
        tests['only_'+r['run'].split('/')[1][:3]] = replay([r])
    dump(D/'g3/sensitivity.json', tests)
    for name, item in tests.items():
        print(name, item['ranking'], item['scores'])


if __name__ == '__main__':
    main()
