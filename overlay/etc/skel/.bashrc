# Only for interactive shells
[[ $- != *i* ]] && return
alias ls='ls --color=auto'
alias ll='ls -la'
alias grep='grep --color=auto'
PS1='\[\e[38;5;141m\]\u@\h\[\e[0m\] \[\e[38;5;111m\]\w\[\e[0m\] \$ '
# Karasu says hello in new terminal windows. To stop her: touch ~/.hush-karasu
if [[ -z $KARASU_GREETED && $TERM == xterm* && -z $SSH_CONNECTION && ! -e ~/.hush-karasu ]]; then
	export KARASU_GREETED=1
	(( ${COLUMNS:-$(tput cols)} >= 90 )) && fastfetch 2>/dev/null
	karasu hello
fi
