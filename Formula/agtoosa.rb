# typed: false
# frozen_string_literal: true

class Agtoosa < Formula
  desc "Unified Graph-Native Engineering Operating System"
  homepage "https://github.com/sky2464/Agtoosa"
  version "0.0.4"
  license "MIT"
  # Copies from the old 1.0.0 formula count as outdated, so 'brew upgrade' replaces them.
  version_scheme 1

  on_macos do
    if Hardware::CPU.arm?
      url "https://github.com/sky2464/Agtoosa/releases/download/v#{version}/agtoosa-v#{version}-darwin-arm64.tar.gz"
      sha256 "116eb5dfcd3643141f0d9ed9c2a014a52299545236e06174e65194f379a82324"
    else
      url "https://github.com/sky2464/Agtoosa/releases/download/v#{version}/agtoosa-v#{version}-darwin-x86_64.tar.gz"
      sha256 "68df39c083f64e6c1d90170fbfdb5a2d0ed76b72866cd9e3e4de48701169ec93"
    end
  end

  on_linux do
    if Hardware::CPU.intel?
      url "https://github.com/sky2464/Agtoosa/releases/download/v#{version}/agtoosa-v#{version}-linux-x86_64.tar.gz"
      sha256 "8dbc150d9f47ba6b2f1db9d3e82f08abe2351452b2d77cc5c485c4774895cd3b"
    end
  end

  def install
    bin.install "agtoosa"
  end

  test do
    assert_match "AgToosa", shell_output("#{bin}/agtoosa version")
  end
end
