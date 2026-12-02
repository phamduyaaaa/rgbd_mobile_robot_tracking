#!/usr/bin/env python3
"""Vẽ đồ thị từ file CSV của tracking_evaluator (để đưa vào báo cáo).

Dùng:  python3 scripts/plot_tracking_log.py ~/.ros/tracking_logs/tracking_xxx.csv [--out thu_muc]
Không có --out thì mở cửa sổ; có --out thì lưu PNG.
Cần matplotlib:  sudo apt install python3-matplotlib
"""
import argparse
import csv
import os

import matplotlib
import numpy as np


def load(path):
    with open(path) as f:
        rows = list(csv.DictReader(f))

    def col(name):
        return np.array([float(r[name]) if r[name] != '' else np.nan for r in rows])
    data = {k: col(k) for k in rows[0] if k not in ('status', 'follower_state')}
    data['status'] = [r['status'] for r in rows]
    data['t'] = data['t'] - data['t'][0]
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('csv')
    ap.add_argument('--out', help='Thư mục lưu PNG')
    ap.add_argument('--desired', type=float, default=1.0, help='Khoảng cách mong muốn (m)')
    args = ap.parse_args()
    if args.out:
        matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    d = load(args.csv)
    t = d['t']
    figs = {}

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.plot(d['gt_x'], d['gt_y'], label='Người (thật)', lw=2, alpha=0.6)
    ax.plot(d['est_x'], d['est_y'], '.', ms=2, label='Người (Kalman)')
    ax.plot(d['robot_x'], d['robot_y'], label='Robot', lw=1.5)
    ax.set_xlabel('x (m)')
    ax.set_ylabel('y (m)')
    ax.set_aspect('equal')
    ax.grid(True)
    ax.legend()
    ax.set_title('Quỹ đạo trong frame odom')
    figs['trajectory'] = fig

    fig, axs = plt.subplots(3, 1, figsize=(9, 8), sharex=True)
    axs[0].plot(t, d['est_err'])
    axs[0].set_ylabel('Sai số vị trí (m)')
    axs[0].set_title('Sai số ước lượng (Kalman so với vị trí thật)')
    axs[1].plot(t, d['gt_dist'], label='Khoảng cách thật')
    axs[1].axhline(args.desired, color='k', ls='--', label='Mong muốn')
    axs[1].set_ylabel('Khoảng cách (m)')
    axs[1].legend()
    axs[2].plot(t, np.degrees(d['gt_bearing']), label='Góc lệch')
    axs[2].axhline(30, color='r', ls=':', label='Mép FOV (±30°)')
    axs[2].axhline(-30, color='r', ls=':')
    axs[2].set_ylabel('Góc (độ)')
    axs[2].set_xlabel('t (s)')
    axs[2].legend()
    for a in axs:
        a.grid(True)
    figs['errors'] = fig

    fig, axs = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
    axs[0].plot(t, d['cmd_v'])
    axs[0].set_ylabel('v (m/s)')
    axs[0].set_title('Lệnh điều khiển /cmd_vel')
    axs[1].plot(t, d['cmd_w'])
    axs[1].set_ylabel('ω (rad/s)')
    axs[1].set_xlabel('t (s)')
    for a in axs:
        a.grid(True)
    figs['commands'] = fig

    if args.out:
        os.makedirs(args.out, exist_ok=True)
        for name, f in figs.items():
            path = os.path.join(args.out, f'{name}.png')
            f.tight_layout()
            f.savefig(path, dpi=150)
            print(path)
    else:
        plt.show()


if __name__ == '__main__':
    main()
