"""Local CLI; no writes to sources or existing report destinations."""
from __future__ import annotations
import argparse
import sys
from typing import NoReturn
from . import __version__
from .compare import compare_files
from .contract import load_contract_file
from .limits import DEFAULT_LIMITS
from .model import Delimiter,IncompleteError
from .report import to_json,to_text
from .results import CompareOptions,FileOptions,ScanOptions,incomplete
from .scan import scan_file
from .source import _validate_local_path

class _UsageError(Exception):
    pass

class _Parser(argparse.ArgumentParser):
    def error(self,message: str) -> NoReturn:
        raise _UsageError(f"Invalid arguments; run {self.prog} --help.")

def _file_flags(parser: argparse.ArgumentParser,prefix: str="") -> None:
    parser.add_argument(f"--{prefix}encoding", help="Input encoding: UTF-8, UTF-16 LE/BE, or Windows-1252. Default: UTF-8 with BOM detection.")
    parser.add_argument(f"--{prefix}delimiter",choices=("comma","semicolon","tab","pipe"), help="CSV delimiter (default: comma).")

def _common_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--contract",metavar="PATH", help="Local JSON preservation contract; columns are exact header names.")
    parser.add_argument("--format",choices=("text","json"),default="text", help="Report format; JSON is deterministic and machine-readable.")
    parser.add_argument("--output",metavar="PATH", help="Create a new local report file; existing destinations are refused.")
    parser.add_argument("--show-values",action="store_true",help="Include escaped, truncated diagnostic values.")

def _parser() -> argparse.ArgumentParser:
    parser=_Parser(prog="datapreserve",description="Local CSV preflight and exact preservation checks.",allow_abbrev=False)
    parser.add_argument("--version",action="version",version=__version__)
    commands=parser.add_subparsers(dest="operation",required=True)
    scan=commands.add_parser("scan",help="Scan one CSV for narrow risk patterns.",allow_abbrev=False)
    scan.add_argument("path", help="Original CSV file to inspect for risk patterns.")
    _file_flags(scan)
    _common_flags(scan)
    compare=commands.add_parser("compare",help="Compare two read CSV snapshots.",allow_abbrev=False)
    compare.add_argument("before", help="Original CSV file.")
    compare.add_argument("after", help="Independently exported CSV file.")
    match=compare.add_mutually_exclusive_group(required=True)
    match.add_argument("--key",action="append",metavar="COLUMN",help="Exact unique header name; repeat for composite keys. No guessed row identities.")
    match.add_argument("--match",choices=("position",),help="Pair by row number rather than identity; required if no --key.")
    _file_flags(compare,"before-")
    _file_flags(compare,"after-")
    _common_flags(compare)
    return parser

def _options(args: argparse.Namespace,prefix: str="") -> FileOptions:
    d=getattr(args,prefix+"delimiter")
    return FileOptions(getattr(args,prefix+"encoding"),Delimiter.from_name(d) if d is not None else Delimiter.COMMA,d is not None)

def _write(text: str,output: str|None) -> int:
    if output is None:
        try:
            sys.stdout.write(text)
            sys.stdout.flush()
        except OSError:
            # A failed buffered stream can otherwise fail to flush again at
            # interpreter shutdown, replacing exit 3 with CPython exit 120.
            # The CLI cannot deliver any further report on an unusable stream.
            try:
                sys.stdout.close()
            except (OSError,ValueError):
                pass
            return 3
        except UnicodeError:
            return 3
        return 0
    try:
        output_path=_validate_local_path(output)
    except IncompleteError:
        print("Report destination must be a supported local path.",file=sys.stderr)
        return 2
    try:
        with output_path.open("x",encoding="utf-8",newline="\n") as stream:
            stream.write(text)
            stream.flush()
    except FileExistsError:
        print("Report destination already exists; no overwrite performed.",file=sys.stderr)
        return 2
    except (OSError,ValueError,UnicodeError):
        print("Report destination could not be written completely.",file=sys.stderr)
        return 3
    return 0

def main(argv: list[str]|None=None) -> int:
    try:
        args=_parser().parse_args(argv)
        try:
            policy=load_contract_file(args.contract) if args.contract is not None else None
            if args.operation=="scan":
                result=scan_file(args.path,ScanOptions(file=_options(args),contract=policy))
            else:
                result=compare_files(args.before,args.after,CompareOptions(before=_options(args,"before_"),after=_options(args,"after_"),
                    keys=tuple(args.key or ()),match_position=args.match=="position",contract=policy))
        except IncompleteError as exc:
            result=incomplete(args.operation,exc.code,DEFAULT_LIMITS,side="pair" if args.operation=="compare" else "before",location=exc.location)
        renderer=to_json if args.format=="json" else to_text
        code=_write(renderer(result,show_values=args.show_values),args.output)
        return code if code else result.exit_code
    except _UsageError as exc:
        print(str(exc),file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Analysis cancelled.",file=sys.stderr)
        return 130
    except Exception:
        print("Unexpected operational error; analysis or output is incomplete.",file=sys.stderr)
        return 3
