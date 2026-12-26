.PHONY: test verify lab

test:
	python3 -I -B haven_multicast.py routes.example.json --check-config
	python3 -B -m unittest discover -s tests -v
	sh -n install.sh
	sh -n tests/network.sh
	sh -n tests/installer.sh

verify: test
	$(CC) -std=c11 -Wall -Werror -fsyntax-only tests/abi.c
	systemd-analyze verify ./haven-multicast.service

lab:
	sh tests/network.sh
