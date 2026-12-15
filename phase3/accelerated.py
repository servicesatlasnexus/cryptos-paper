"""One-shot PAPER validation, isolated from V2. Public observations, never orders."""
import argparse
import copy
import json
import math
import os
import pathlib
import time
import urllib.request
import suivi

TEST_ID = 'hype-autonomy-20261214'


def initial():
    cfg, _ = suivi.frozen()
    fx = json.loads((suivi.P / 'frozen/selection.json').read_text())['fx']
    capital = cfg['reference_capital_cad'] / fx
    return dict(test_id=TEST_ID, mode='PAPER_ONLY_ACCELERATED_NOT_V2', phase='ARMED',
                enabled=True, events=[], portfolio=dict(initial=capital, cash=capital,
                equity=capital, peak=capital, drawdown=0, realized=0, trades=0, position=None))


def transition(state, price, now, spec, run_id, event):
    """Use the original accounting engine with explicit test-only signals."""
    if state['test_id'] != TEST_ID or state['mode'] != 'PAPER_ONLY_ACCELERATED_NOT_V2':
        raise ValueError('Wrong validation portfolio')
    if state['phase'] == 'DONE':
        return state
    if state['phase'] not in ('ARMED', 'OPEN'):
        raise ValueError('Unknown phase; refusing to reset')
    if event not in ('schedule', 'workflow_dispatch'):
        raise ValueError('Unsupported hosted trigger')
    if not run_id or not math.isfinite(price) or price <= 0:
        raise ValueError('Invalid run or price')
    if state['phase'] == 'OPEN':
        if run_id == state['buy_run_id'] or now - state['buy_time'] < 3000:
            return state  # retries / simultaneous schedule+dispatch must not close early
    cfg, _ = suivi.frozen()
    st = copy.deepcopy(state)
    opening = st['phase'] == 'ARMED'
    signal = dict(entry=opening, exit=not opening, stopdist=price * .3, trail=0, hold=999999)
    # An instantaneous observed quote, not an invented historical OHLC candle.
    # With O=H=L=C=observed price, there is no claimed intrabar price path.
    rec = suivi.advance(st['portfolio'], [now, price, price, price, price, 0, 0, 0],
                        signal, None, spec, cfg)
    expected = 'BUY' if opening else 'SELL'
    if [e['type'] for e in rec['events']] != [expected]:
        raise ValueError('Expected exactly one ' + expected + ': ' + json.dumps(rec['events']))
    trade = rec['events'][0]
    st['events'].append(dict(trade=trade, observed_at=suivi.iso(now), reference_price=price,
                            run_id=run_id, trigger=event,
                            run_url='https://github.com/servicesatlasnexus/cryptos-paper/actions/runs/' + run_id,
                            fee_rate=cfg['fee_taker'], slippage_rate=cfg['slippage'],
                            slippage_usd=abs(trade['price'] - price) * trade['qty'],
                            portfolio=copy.deepcopy(st['portfolio'])))
    if opening:
        st.update(phase='OPEN', buy_run_id=run_id, buy_time=now)
    else:
        st.update(phase='DONE', enabled=False, sell_run_id=run_id, completed_at=suivi.iso(now))
        if st['portfolio']['position'] is not None or st['portfolio']['trades'] != 1:
            raise ValueError('Invalid terminal portfolio')
    return st


def observe(root, run_id):
    now = int(suivi.api('Time', root, run_id)['unixtime'])
    spec = next(iter(suivi.api('AssetPairs?pair=HYPEUSD', root, run_id).values()))
    # Fixed public endpoint only; no API key, signing or order endpoint.
    req = urllib.request.Request('https://api.kraken.com/0/public/Ticker?pair=HYPEUSD',
                                 headers={'User-Agent': 'CRYPTOS-paper-validation/1'})
    raw = urllib.request.urlopen(req, timeout=25).read()
    (root / 'raw' / (run_id + '_Ticker.json')).write_bytes(raw)
    payload = json.loads(raw)
    if payload['error']:
        raise ValueError(str(payload['error']))
    price = float(next(iter(payload['result'].values()))['c'][0])
    if abs(now - time.time()) > 300:
        raise ValueError('Clock disagreement')
    return price, now, spec


def execute(root):
    # Explicitly seeded state is mandatory: a deleted file must never re-arm.
    path = root / 'etat.json'
    state = json.loads(path.read_text())
    if state['phase'] == 'DONE':
        print('Validation DONE: permanently disarmed; V2 continues.')
        return
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise ValueError('Execution requires GitHub Actions')
    run_id = os.environ['GITHUB_RUN_ID']
    if str(os.environ.get('GITHUB_RUN_ATTEMPT', '1')) != '1':
        print('Rerun skipped: waiting for a new hourly execution.')
        return
    price, now, spec = observe(root, run_id)
    updated = transition(state, price, now, spec, run_id, os.environ['GITHUB_EVENT_NAME'])
    if updated != state:
        suivi.atomic(path, json.dumps(updated, indent=2) + '\n')
    # Canonical state embeds the full journal; export can always be regenerated.
    suivi.atomic(root / 'journal.jsonl', ''.join(json.dumps(e) + '\n' for e in updated['events']))
    print(json.dumps(updated, indent=2))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--state-dir', required=True, type=pathlib.Path)
    execute(ap.parse_args().state_dir)
