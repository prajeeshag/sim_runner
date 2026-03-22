#!/usr/bin/env bash

function main() {
    echo "Event: $1, Workflow: $2, Point: $3, Name: $4, Message: $5"
    echo "Workflow dir: $CYLC_WORKFLOW_RUN_DIR"
}

main "$@"
