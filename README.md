# ameyaSAVE

# usage
1. push your code to GitHub (the EC2s run what's on GitHub, not what's on your laptop)
2. `python3 dooby.py`
3. that's it :) every node's messages show up in your terminal, and the EC2s get destroyed when it ends

# options
- `python3 dooby.py --keep` leaves the EC2s running so the next run skips the torch install
- `python3 dooby.py --fresh` rebuilds every EC2 from scratch

# sending a message from a node
```python
import report
report.say("anything you want to see on your laptop")
```
Full output of each node (including crashes) is saved in `logs/node<N>.log`.

# testing locally without AWS
terminal 1: `python3 server.py`
terminal 2: `python3 src/main.py 0`
