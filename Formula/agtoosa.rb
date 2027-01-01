# typed: false
# frozen_string_literal: true

class Agtoosa < Formula
  desc "Unified Graph-Native Engineering Operating System"
  homepage "https://github.com/sky2464/Agtoosa"
  version "0.1.1"
  license "MIT"
  # Copies from the old 1.0.0 formula count as outdated, so 'brew upgrade' replaces them.
  version_scheme 1

  on_macos do
    if Hardware::CPU.arm?
      url "https://github.com/sky2464/Agtoosa/releases/download/v#{version}/agtoosa-v#{version}-darwin-arm64.tar.gz"
      sha256 "b315864be3e998cff3d0f28a41a2c137975b1583b305f427651ecedf40d746c2"
    else
      url "https://github.com/sky2464/Agtoosa/releases/download/v#{version}/agtoosa-v#{version}-darwin-x86_64.tar.gz"
      sha256 "07462fd1047c1c1ccdf21391ec300a9854696185e6080647d036132b314d8360"
    end
  end

  on_linux do
    if Hardware::CPU.intel?
      url "https://github.com/sky2464/Agtoosa/releases/download/v#{version}/agtoosa-v#{version}-linux-x86_64.tar.gz"
      sha256 "0cff6a9a3ea713a5790aa235c86d17cac29562634348314c910f4a8dccedd6d8"
    end
  end

  def install
    bin.install "agtoosa"
  end

  test do
    assert_match "AgToosa", shell_output("#{bin}/agtoosa version")
  end
end
