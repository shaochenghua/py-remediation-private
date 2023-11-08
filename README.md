# Py-remediation

A set of scripts used to perform PDB archive remediations at each of the wwPDB
sites.

Install
-------

This package does not need to be installed but instead uses relative imports. This
ensures it can be run on the OneDep production server without affecting the environment

Usage
-----

Most of these scripts use OneDep packages and so cannot be run locally. Instead, they
must be run from a OneDep production environment.

Documentation
-------------

Descriptions of how each remediation project should be run can be found in README.md 
files located within the remediation project directory. For example, 
`remediation/peptide_backbone/README.md` contains the steps that were run at each site
for the peptide backbone remediation.
