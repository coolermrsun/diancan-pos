"""
Local python-for-android recipe: reportlab 4.2.5 (pure Python).

Background
----------
python-for-android (p4a) ships a built-in `reportlab` recipe pinned to an old
Mercurial commit `fe660f227cac` downloaded from hg.reportlab.com. That URL
returns 404 for reportlab 4.x, and that old recipe is a
CompiledComponentsPythonRecipe requiring freetype — none of which reportlab
4.2.5 needs: since reportlab 4.x it is a pure-Python, platform-independent
`py3-none-any` wheel (and its `_rl_accel` C extension was removed).

This local recipe overrides the built-in one (p4a prefers `p4a.local_recipes`
directories over its own `recipes/` folder). It installs the pure-Python
reportlab 4.2.5 wheel straight into the target site-packages directory.

The wheel's only runtime dependencies are Pillow (provided by the p4a Pillow
recipe) and chardet (pure Python, installed here via pip).
"""

import glob
from os.path import basename, join

from pythonforandroid.logger import info, shprint
from pythonforandroid.recipe import PythonRecipe


class ReportLabRecipe(PythonRecipe):
    version = '4.2.5'
    # Platform-independent wheel from PyPI (files.pythonhosted.org).
    url = (
        'https://files.pythonhosted.org/packages/73/12/'
        '6444906db1bc65d3a8118afb089d53c7eeca0726164f51eb3599de1d0665/'
        'reportlab-4.2.5-py3-none-any.whl'
    )
    site_packages_name = 'reportlab'
    depends = ['python3']
    call_hostpython_via_targetpython = False
    hostpython_prerequisites = []

    def build_arch(self, arch):
        destination = self.ctx.get_python_install_dir(arch.arch)

        # p4a caches the downloaded file under ctx.packages_path/<recipe>/.
        # Install the .whl itself (pip can't install from the unpacked dir:
        # a wheel's contents have no setup.py/pyproject.toml).
        wheel_name = basename(self.url)
        wheel_path = join(self.ctx.packages_path, self.name, wheel_name)
        if not glob.glob(wheel_path):
            # Fall back to any .whl in the unpacked build dir.
            candidates = glob.glob(join(self.get_build_dir(arch.arch), '*.whl'))
            if not candidates:
                raise RuntimeError(
                    'reportlab wheel not found ({} / build dir {})'.format(
                        wheel_path, self.get_build_dir(arch.arch)))
            wheel_path = candidates[0]

        info('Installing reportlab {} wheel into site-packages'.format(
            self.version))
        shprint(
            self._host_recipe.pip,
            'install',
            wheel_path,
            '--no-deps',
            '--ignore-installed',
            '--target',
            destination,
            _env=self.get_hostrecipe_env(arch),
        )

        # chardet is reportlab's only pure-Python dependency not covered by a
        # p4a recipe (Pillow is built by the Pillow recipe).
        shprint(
            self._host_recipe.pip,
            'install',
            'chardet',
            '--no-deps',
            '--ignore-installed',
            '--target',
            destination,
            _env=self.get_hostrecipe_env(arch),
        )


recipe = ReportLabRecipe()
