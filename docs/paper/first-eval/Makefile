# Build both language PDFs. Usage: make (builds zh + en)
XELATEX ?= xelatex
.PHONY: all zh en clean
all: zh en
zh:
	cd . && $(XELATEX) -interaction=nonstopmode -halt-on-error main_zh.tex >/dev/null && $(XELATEX) -interaction=nonstopmode -halt-on-error main_zh.tex >/dev/null
en:
	cd . && $(XELATEX) -interaction=nonstopmode -halt-on-error main_en.tex >/dev/null && $(XELATEX) -interaction=nonstopmode -halt-on-error main_en.tex >/dev/null
clean:
	rm -f *.aux *.log *.out *.toc *.bbl *.blg
