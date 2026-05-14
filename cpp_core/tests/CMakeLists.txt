find_package(GTest REQUIRED)

add_executable(quant_tests
    test_indicators.cpp
    test_engine.cpp
)

target_link_libraries(quant_tests 
    PRIVATE 
    quant_core_lib 
    GTest::gtest 
    GTest::gtest_main
)

add_test(NAME quant_tests COMMAND quant_tests)
