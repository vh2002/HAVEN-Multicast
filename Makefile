.PHONY: test verify lab checksums

test:
	python3 -I -B haven_multicast.py routes.example.json --check-config
	python3 -B -m unittest discover -s tests -v
	sh -n install.sh
	sh -n tests/network.sh
	sh -n tests/installer.sh

verify: test
	$(CC) -std=c11 -Wall -Werror -fsyntax-only tests/abi.c
	systemd-analyze verify ./haven-multicast.service
	sha256sum -c SHA256SUMS

lab:
	sh tests/network.sh

checksums:
	sha256sum haven_multicast.py haven-multicast.service install.sh routes.example.json > SHA256SUMS
