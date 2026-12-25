# Makes the Xcode project for the robot: ruby make.rb
require 'xcodeproj'
p = Xcodeproj::Project.new('Robot.xcodeproj')
t = p.new_target(:ui_test_bundle, 'Robot', :ios, '17.0')
t.add_file_references([p.new_file('Robot.swift'), p.new_file('Phone.swift'), p.new_file('Pad.swift')])
t.build_configurations.each { |c| c.build_settings.merge!('GENERATE_INFOPLIST_FILE' => 'YES', 'PRODUCT_BUNDLE_IDENTIFIER' => 'app.tuandev.robot', 'SWIFT_VERSION' => '5.0', 'CODE_SIGNING_ALLOWED' => 'NO') }
s = Xcodeproj::XCScheme.new
s.add_test_target(t)
s.save_as(p.path, 'Robot')
p.save
