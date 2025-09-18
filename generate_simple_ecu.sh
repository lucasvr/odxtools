#!/bin/bash

set -e

python ./examples/mksimple_ecu-pdx.py examples/simple_ecu.pdx
mkdir -p examples/simple_ecu
unzip -d examples/simple_ecu -o examples/simple_ecu.pdx
xmllint --noout --schema schema/odx.xsd examples/simple_ecu/DummySensor.odx-d