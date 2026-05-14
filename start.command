#!/bin/bash
cd /Users/a/Documents/claudecodetest/newsbot
export $(cat .env | grep -v '#' | xargs)
python main.py