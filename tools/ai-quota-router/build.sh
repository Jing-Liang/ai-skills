set -e
dir="AI Quota.app/Contents"
cp read.py notices.py QuickReturn.lua "$dir/Resources/"
swiftc -module-cache-path /tmp/ljquota-mod -parse-as-library Quota.swift -o "$dir/MacOS/Quota"
codesign --force --sign - 'AI Quota.app'
