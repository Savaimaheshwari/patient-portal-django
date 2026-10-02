from os.path import join

name ='savai maheshwari'
reverse_name = name[::-1]
reverse_name = ''

for ch in name:
    if ch != ' ':
        reverse_name =  ch + reverse_name

print(reverse_name)

list_number =[10,50,20,10,7,89,10,24]

unique_list = []
for item in list_number:
    if item not in unique_list:
        unique_list.append(item)
print(unique_list)
unique_list = list(set(list_number))
print(unique_list)

unit_num_dict  = dict()
for item in list_number:
    unit_num_dict[item] = unit_num_dict.get(item, 0) + 1
print(unit_num_dict)

from collections import Counter

count = Counter(list_number)
print(count)

data = ['savai', 'rahul', 'jay', 'keyur', 'dharmesh']
dict_data = {}
for item in data:
    length = len(item)
    if length not in dict_data:
        dict_data[length] = []
        dict_data[length].append(item)
    else:
        dict_data[length].append(item)


list_data = [1,4,[7],[2,3],5, [8,9,[10]],15]
new_list_data = []
def flat_list(current_list):
    for item in current_list:
        if isinstance(item, list):
            flat_list(item)
        else:
            new_list_data.append(item)
flat_list(list_data)
print(new_list_data)


nums = [1, 2, 3, 4, 5]
square_numbers = [num * num for num in nums]
print(square_numbers)
nums = [1, 2, 3, 4, 5, 6, 7, 8]
eve_numbers = [ num for num in nums if num %2 == 0]
print(eve_numbers)
words = ["python", "java", "sql"]
upper_words = [word.upper() for word in words]
print(upper_words)
words = ["apple", "banana", "cat", "dog"]
len_words = [word.__len__() for word in words]
print(len_words)
nums = [5, 12, 8, 20, 3, 15]
range_nums = [num for num in nums if num > 10]
print(range_nums)
eve_numbers = [ num * num for num in range(1,11) if num %2 == 0]
print(eve_numbers)
text = "interview"
vowel_word = "".join([ch for ch in text if ch not in ['a', 'e', 'i', 'o', 'u']])
print(vowel_word)
words = ["apple", "banana", "avocado", "cat", "ant"]
a_world = [word for word in words if word.startswith('a')]
print(a_world)
nums = [10, -5, 3, -2, 8, -1]
replace_num = [num if num >= 0 else 0 for num in nums]
print(replace_num)