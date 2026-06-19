from sentra.pipecat_app import bot as sentra_bot
from sentra.pipecat_app import main


async def bot(runner_args):
    await sentra_bot(runner_args)


if __name__ == "__main__":
    main()
