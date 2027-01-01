# typed: false
# frozen_string_literal: true

class Agtoosa < Formula
  desc "Unified Graph-Native Engineering Operating System"
  homepage "https://github.com/sky2464/Agtoosa"
  version "0.1.4"
  license "MIT"
  # Copies from the old 1.0.0 formula count as outdated, so 'brew upgrade' replaces them.
  version_scheme 1

  on_macos do
    if Hardware::CPU.arm?
      url "https://github.com/sky2464/Agtoosa/releases/download/v#{version}/agtoosa-v#{version}-darwin-arm64.tar.gz"
      sha256 "c1f8338b2994ac4b9345af02fe948a0804bde78a6bf17328b2ca340869154594"
    else
      url "https://github.com/sky2464/Agtoosa/releases/download/v#{version}/agtoosa-v#{version}-darwin-x86_64.tar.gz"
      sha256 "99e200dbeba23d6802dc85b68698def0f30500709a32527d9df3c3a45a06b535"
    end
  end

  on_linux do
    if Hardware::CPU.intel?
      url "https://github.com/sky2464/Agtoosa/releases/download/v#{version}/agtoosa-v#{version}-linux-x86_64.tar.gz"
      sha256 "fa3bd0eb0069040494e9b624a865ef38cb6721a4c6110950b0d48ddfd9b9a8ce"
    end
  end

  def install
    bin.install "agtoosa"
  end

  test do
    assert_match "AgToosa", shell_output("#{bin}/agtoosa version")
  end
end
