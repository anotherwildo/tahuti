# Built on Fedora Copr. The version comes from pyproject.toml (see .copr/Makefile);
# the fallback below is only used for a manual rpmbuild.
%global fallback_version 0.4.0

Name:           tahuti
Version:        %{?pkg_version}%{!?pkg_version:%{fallback_version}}
Release:        1%{?dist}
Summary:        Thoth tarot companion: readings, correspondences and a library

License:        MIT
URL:            https://github.com/anotherwildo/tahuti
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch
BuildRequires:  python3-devel
BuildRequires:  desktop-file-utils
BuildRequires:  python3dist(pytest)

Requires:       google-noto-sans-hebrew-fonts

%description
Tahuti is a Thoth tarot companion for Linux: readings, correspondences and a
searchable library of your own copies of Crowley's works.

%prep
%autosetup -n %{name}-%{version}

%generate_buildrequires
%pyproject_buildrequires

%build
%pyproject_wheel

%install
%pyproject_install
%pyproject_save_files -L tahuti
desktop-file-install --dir=%{buildroot}%{_datadir}/applications \
    data/tahuti.desktop
install -Dpm 0644 tahuti/icons/tahuti.svg \
    %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/tahuti.svg

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/tahuti.desktop
%pyproject_check_import -e 'tahuti.gui'
export QT_QPA_PLATFORM=offscreen
%pytest -v tests

%files -f %{pyproject_files}
%license LICENSE
%doc README.md
%{_bindir}/tahuti
%{_datadir}/applications/tahuti.desktop
%{_datadir}/icons/hicolor/scalable/apps/tahuti.svg

%changelog
* Wed Dec 30 2026 anotherwildo - 0.4.0-1
- Tools › Astrological Chart: planets, lunar nodes, angles, houses and aspects
  for any moment from 1800 to 2100, each with its Thoth cards
- Tahuti Study: the sky now, on the Today page

* Sun Dec 27 2026 anotherwildo - 0.3.1-1
- Tahuti for macOS and Windows

* Sat Dec 19 2026 anotherwildo - 0.3.0-1
- Interpret readings with a local model through Ollama, citing passages from your
  own books (optional: the Interpret button appears only when Ollama is running)
- Tahuti Study: Interpret with Ollama; runs on the host network, listening only
  on 127.0.0.1

* Sat Dec 19 2026 anotherwildo - 0.2.0-1
- Tools › Thelemic Date Calculator: the Thelemic date of any moment in any time zone
- No Anno for dates before the spring equinox of 1904; Anno 0 written as "0"

* Wed Dec 09 2026 anotherwildo - 0.1.0-1
- First RPM package, built on Fedora Copr
