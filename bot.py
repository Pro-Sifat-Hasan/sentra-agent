from pipecat.runner.types import RunnerArguments
from sentra.transport.pipecat.app import bot as sentra_bot
from sentra.transport.pipecat.app import main


async def bot(runner_args: RunnerArguments) -> None:
    await sentra_bot(runner_args)


if __name__ == "__main__":
    main()
