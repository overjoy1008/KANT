#include <iostream>
#include <string>
using namespace std;

struct Student {
	string name;
	int age;
	double score;
};

int main() {
	Student s1;
	s1.name = "Minho";
	s1.age = 20;
	s1.score = 95.5;

	cout << "이름: " << s1.name << endl;
	cout << "나이: " << s1.age << endl;
	cout << "점수: " << s1.score << endl;

	return 0;
}
