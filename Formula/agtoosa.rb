# typed: false
# frozen_string_literal: true

class Agtoosa < Formula
  desc "Unified Graph-Native Engineering Operating System"
  homepage "https://github.com/sky2464/Agtoosa"
  version "0.0.8"
  license "MIT"
  # Copies from the old 1.0.0 formula count as outdated, so 'brew upgrade' replaces them.
  version_scheme 1

  on_macos do
    if Hardware::CPU.arm?
      url "https://github.com/sky2464/Agtoosa/releases/download/v#{version}/agtoosa-v#{version}-darwin-arm64.tar.gz"
      sha256 "c09a89b8a37fb6a60e3893c0750933592e5ca8fbe4c890838600df165a65c3a6"
    else
      url "https://github.com/sky2464/Agtoosa/releases/download/v#{version}/agtoosa-v#{version}-darwin-x86_64.tar.gz"
      sha256 "44bb5228767fbc6f1b0e68a80283467b4a078cbc4a05435a8f0ad66fa5dcab30"
    end
  end

  on_linux do
    if Hardware::CPU.intel?
      url "https://github.com/sky2464/Agtoosa/releases/download/v#{version}/agtoosa-v#{version}-linux-x86_64.tar.gz"
      sha256 "b31ca025579d7683e54d352df3eccf5764e6c0baba1cf8b0415af2db1ce1717c"
    end
  end

  def install
    bin.install "agtoosa"
  end

  test do
    assert_match "AgToosa", shell_output("#{bin}/agtoosa version")
  end
end
