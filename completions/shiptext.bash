# Bash programmable completion for shiptext.
#
# Source this file from ~/.bashrc:
#   source /path/to/shiptext/completions/shiptext.bash

_shiptext_complete_paths() {
    local prefix="$1"
    mapfile -t COMPREPLY < <(compgen -f -- "$prefix")
    compopt -o filenames 2>/dev/null
}

_shiptext_complete_values() {
    local values="$1"
    local prefix="$2"
    COMPREPLY=( $(compgen -W "$values" -- "$prefix") )
}

_shiptext() {
    local cur prev option value
    local -a options
    cur=${COMP_WORDS[COMP_CWORD]}
    prev=${COMP_WORDS[COMP_CWORD-1]}

    options=(
        --help -h --version
        --config -c --art
        --stars --stars-color --stars-density
        -x -y --width -W --height -H
        --fps -f --spawn-rate -s
        --lifetime -l --lifetime-min -lm --lifetime-max -lx
        --direction -d
        --color -C --background-color -bg
        --easing -e --easing-type -et
        --fade-in -fi --fade-out -fo --fade-type -ft
        --alpha-type -at --alpha-min -am --alpha-max -ax
        --socket -S --info -i
        --interactive --visual-mode --prefill
        --clear-on-resize --ignore-runtime-exceptions
    )

    # Complete values when the current word uses --option=value syntax.
    if [[ "$cur" == *=* ]]; then
        option=${cur%%=*}
        value=${cur#*=}
        case "$option" in
            --config|-c|--art|--socket|-S)
                _shiptext_complete_paths "$value"
                COMPREPLY=( "${COMPREPLY[@]/#/$option=}" )
                return
                ;;
            --stars)
                _shiptext_complete_values "off on" "$value"
                ;;
            --info|-i)
                _shiptext_complete_values "off simple detailed" "$value"
                ;;
            --clear-on-resize|--ignore-runtime-exceptions)
                _shiptext_complete_values "on off" "$value"
                ;;
            --easing|-e)
                _shiptext_complete_values "linear quad cubic exponential exp sine sin" "$value"
                ;;
            --easing-type|-et)
                _shiptext_complete_values "in out inout in-out" "$value"
                ;;
            --fade-type|-ft)
                _shiptext_complete_values "default random distance invdistance" "$value"
                ;;
            --alpha-type|-at)
                _shiptext_complete_values "distance random" "$value"
                ;;
            --interactive)
                _shiptext_complete_values "default screensaver block" "$value"
                ;;
            --visual-mode)
                _shiptext_complete_values "normal no-shape depth no-depth color fade" "$value"
                ;;
            --direction|-d)
                _shiptext_complete_values "left right" "$value"
                ;;
            --color|-C)
                _shiptext_complete_values "random randombright black red green yellow blue magenta cyan white brightblack brightred brightgreen brightyellow brightblue brightmagenta brightcyan brightwhite" "$value"
                ;;
            --background-color|-bg|--stars-color)
                _shiptext_complete_values "default black red green yellow blue magenta cyan white brightblack brightred brightgreen brightyellow brightblue brightmagenta brightcyan brightwhite" "$value"
                ;;
            *)
                COMPREPLY=()
                ;;
        esac
        COMPREPLY=( "${COMPREPLY[@]/#/$option=}" )
        return
    fi

    # Options that require a value.
    case "$prev" in
        --config|-c|--art|--socket|-S)
            _shiptext_complete_paths "$cur"
            return
            ;;
        --stars)
            if [[ "$cur" != -* ]]; then
                _shiptext_complete_values "off on" "$cur"
                return
            fi
            ;;
        --info|-i)
            if [[ "$cur" != -* ]]; then
                _shiptext_complete_values "off simple detailed" "$cur"
                return
            fi
            ;;
        --clear-on-resize|--ignore-runtime-exceptions)
            if [[ "$cur" != -* ]]; then
                _shiptext_complete_values "on off" "$cur"
                return
            fi
            ;;
        --easing|-e)
            _shiptext_complete_values "linear quad cubic exponential exp sine sin" "$cur"
            return
            ;;
        --easing-type|-et)
            _shiptext_complete_values "in out inout in-out" "$cur"
            return
            ;;
        --fade-type|-ft)
            _shiptext_complete_values "default random distance invdistance" "$cur"
            return
            ;;
        --alpha-type|-at)
            _shiptext_complete_values "distance random" "$cur"
            return
            ;;
        --interactive)
            _shiptext_complete_values "default screensaver block" "$cur"
            return
            ;;
        --visual-mode)
            _shiptext_complete_values "normal no-shape depth no-depth color fade" "$cur"
            return
            ;;
        --direction|-d)
            _shiptext_complete_values "left right" "$cur"
            return
            ;;
        --color|-C)
            _shiptext_complete_values "random randombright black red green yellow blue magenta cyan white brightblack brightred brightgreen brightyellow brightblue brightmagenta brightcyan brightwhite" "$cur"
            return
            ;;
        --background-color|-bg|--stars-color)
            _shiptext_complete_values "default black red green yellow blue magenta cyan white brightblack brightred brightgreen brightyellow brightblue brightmagenta brightcyan brightwhite" "$cur"
            return
            ;;
    esac

    if [[ "$cur" == -* ]]; then
        COMPREPLY=( $(compgen -W "${options[*]}" -- "$cur") )
        return
    fi

    # shiptext has no positional arguments.
    COMPREPLY=()
}

complete -F _shiptext shiptext
