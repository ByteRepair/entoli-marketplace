#!/bin/bash
set -e

if ! command -v node &> /dev/null || ! command -v npm &> /dev/null; then
  echo "❌ Error: Node.js 18+ (with npm/npx) is required."
  exit 1
fi

if [ "$(node -v | cut -d'v' -f2 | cut -d'.' -f1)" -lt 18 ]; then
  echo "❌ Error: Node.js 18 or higher is required"
  echo "   Current version: $(node -v)"
  exit 1
fi

# Use pnpm from PATH; if it is missing run it through npx, so nothing is
# installed globally on the user's machine.
if ! command -v pnpm &> /dev/null; then
  if ! command -v npx &> /dev/null; then
    echo "❌ Error: pnpm is not installed and npx is not available."
    exit 1
  fi
  pnpm() { npx --yes pnpm "$@"; }
fi

echo "📦 Bundling React app to single HTML artifact..."

# Check if we're in a project directory
if [ ! -f "package.json" ]; then
  echo "❌ Error: No package.json found. Run this script from your project root."
  exit 1
fi

# Check if index.html exists
if [ ! -f "index.html" ]; then
  echo "❌ Error: No index.html found in project root."
  echo "   This script requires an index.html entry point."
  exit 1
fi

# Install bundling dependencies only when they are not already there
if [ ! -x "node_modules/.bin/parcel" ] || [ ! -x "node_modules/.bin/html-inline" ]; then
  echo "📦 Installing bundling dependencies..."
  pnpm add -D parcel @parcel/config-default parcel-resolver-tspaths html-inline
fi

# Create Parcel config with tspaths resolver
if [ ! -f ".parcelrc" ]; then
  echo "🔧 Creating Parcel configuration with path alias support..."
  cat > .parcelrc << 'EOF'
{
  "extends": "@parcel/config-default",
  "resolvers": ["parcel-resolver-tspaths", "..."]
}
EOF
fi

# Clean previous build
echo "🧹 Cleaning previous build..."
rm -rf dist bundle.html

# Build with Parcel
echo "🔨 Building with Parcel..."
pnpm exec parcel build index.html --dist-dir dist --no-source-maps

# Inline everything into single HTML
echo "🎯 Inlining all assets into single HTML file..."
pnpm exec html-inline dist/index.html > bundle.html

# Get file size
FILE_SIZE=$(du -h bundle.html | cut -f1)

echo ""
echo "✅ Bundle complete!"
echo "📄 Output: bundle.html ($FILE_SIZE)"
echo ""
echo "You can now publish this single HTML file as an artifact in Entoli."
echo "To test locally: open bundle.html in your browser"