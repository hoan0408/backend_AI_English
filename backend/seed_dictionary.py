"""
Script to seed common English-Vietnamese vocabulary into dictionary_words table.
Includes:
1. Core curriculum words from content_pack.py (96 words)
2. Existing flashcards from MySQL flashcards table
3. Over 300+ essential Oxford/CEFR high-frequency vocabulary words
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.core.database import SessionLocal
from app.models.dictionary import DictionaryWord
from app.models.flashcard import Flashcard
from content_pack import VOCABULARY

# Curated list of high-frequency words with accurate IPA, parts of speech, natural Vietnamese meaning, English definition, and sample sentence
COMMON_VOCABULARY = [
    # Daily Essentials & Greetings
    ("hello", "/həˈloʊ/", "exclamation", "xin chào", "Used as a greeting or to begin a conversation.", "Hello, how are you today?", "Xin chào, hôm nay bạn thế nào?", "A1"),
    ("goodbye", "/ɡʊdˈbaɪ/", "exclamation", "tạm biệt", "Used to express good wishes when parting.", "Goodbye! See you tomorrow.", "Tạm biệt! Hẹn gặp lại bạn vào ngày mai.", "A1"),
    ("please", "/pliːz/", "adverb", "làm ơn, xin vui lòng", "Used as a polite addition to requests.", "Please close the window.", "Làm ơn đóng cửa sổ lại.", "A1"),
    ("thank", "/θæŋk/", "verb", "cảm ơn", "To express gratitude to someone.", "Thank you very much for your help.", "Cảm ơn bạn rất nhiều vì sự giúp đỡ.", "A1"),
    ("welcome", "/ˈwelkəm/", "adjective", "được hoan nghênh; không có gì (sau khi cảm ơn)", "Kindly received; pleasing.", "You are welcome to join us.", "Bạn rất được hoan nghênh tham gia cùng chúng tôi.", "A1"),
    ("sorry", "/ˈsɔːri/", "adjective", "xin lỗi, lấy làm tiếc", "Feeling distress, regret, or sympathy.", "I am sorry for being late.", "Tôi xin lỗi vì đã đến muộn.", "A1"),
    ("excuse", "/ɪkˈskjuːz/", "verb", "thứ lỗi, miễn cho", "To pardon or forgive a minor fault.", "Excuse me, where is the restroom?", "Xin lỗi, nhà vệ sinh ở đâu vậy?", "A1"),
    ("yes", "/jes/", "exclamation", "vâng, đúng, có", "Used to give an affirmative response.", "Yes, I agree with you.", "Vâng, tôi đồng ý với bạn.", "A1"),
    ("no", "/noʊ/", "exclamation", "không", "Used to give a negative response.", "No, that is not what I meant.", "Không, đó không phải là ý tôi muốn nói.", "A1"),

    # People & Family
    ("family", "/ˈfæməli/", "noun", "gia đình", "A group of one or more parents and their children living together.", "I love spending weekends with my family.", "Tôi thích dành những ngày cuối tuần bên gia đình.", "A1"),
    ("friend", "/frend/", "noun", "bạn bè, người bạn", "A person with whom one has a bond of mutual affection.", "She is my best friend from high school.", "Cô ấy là người bạn thân nhất của tôi từ thời cấp ba.", "A1"),
    ("parent", "/ˈperənt/", "noun", "bố hoặc mẹ, phụ huynh", "A father or mother.", "Parents play a key role in raising children.", "Cha mẹ đóng vai trò quan trọng trong việc nuôi dạy con cái.", "A1"),
    ("mother", "/ˈmʌðər/", "noun", "mẹ", "A female parent.", "My mother makes the best soup.", "Mẹ tôi nấu món súp ngon nhất.", "A1"),
    ("father", "/ˈfɑːðər/", "noun", "bố, cha", "A male parent.", "His father works as an engineer.", "Bố anh ấy làm việc như một kỹ sư.", "A1"),
    ("brother", "/ˈbrʌðər/", "noun", "anh trai, em trai", "A man or boy in relation to other children of his parents.", "My brother loves playing football.", "Anh trai tôi rất thích chơi bóng đá.", "A1"),
    ("sister", "/ˈsɪstər/", "noun", "chị gái, em gái", "A woman or girl in relation to other children of her parents.", "My sister is studying at university.", "Chị gái tôi đang học đại học.", "A1"),
    ("person", "/ˈpɜːrsn/", "noun", "con người, một người", "A human being regarded as an individual.", "He is a very kind and thoughtful person.", "Anh ấy là một người rất tốt bụng và chu đáo.", "A1"),
    ("people", "/ˈpiːpl/", "noun", "mọi người, con người", "Human beings in general or considered collectively.", "Many people gathered in the park today.", "Rất nhiều người đã tụ tập ở công viên hôm nay.", "A1"),
    ("child", "/tʃaɪld/", "noun", "đứa trẻ, con cái", "A young human being below the age of puberty.", "Every child needs love and education.", "Mỗi đứa trẻ đều cần tình yêu thương và sự giáo dục.", "A1"),
    ("children", "/ˈtʃɪldrən/", "noun", "trẻ em, những đứa trẻ", "Plural of child.", "The children are playing happily in the garden.", "Bọn trẻ đang chơi đùa vui vẻ trong vườn.", "A1"),
    ("teacher", "/ˈtiːtʃər/", "noun", "giáo viên, thầy cô giáo", "A person who teaches, especially in a school.", "Our English teacher is very supportive.", "Giáo viên tiếng Anh của chúng tôi rất nhiệt tình giúp đỡ.", "A1"),
    ("student", "/ˈstuːdnt/", "noun", "học sinh, sinh viên", "A person who is studying at a school or college.", "She is a hard-working medical student.", "Cô ấy là một sinh viên y khoa chăm chỉ.", "A1"),
    ("colleague", "/ˈkɑːliːɡ/", "noun", "đồng nghiệp", "A person with whom one works in a profession or business.", "I have lunch with my colleagues every day.", "Tôi ăn trưa với các đồng nghiệp mỗi ngày.", "A2"),
    ("manager", "/ˈmænɪdʒər/", "noun", "người quản lý, trưởng phòng", "A person responsible for controlling or administering an organization.", "The project manager reviewed our progress.", "Người quản lý dự án đã xem xét tiến độ của chúng tôi.", "A2"),
    ("customer", "/ˈkʌstəmər/", "noun", "khách hàng", "A person who buys goods or services from a shop or business.", "We strive to satisfy every customer.", "Chúng tôi cố gắng làm hài lòng mọi khách hàng.", "A2"),

    # Time & Days
    ("time", "/taɪm/", "noun", "thời gian, lúc", "The indefinite continued progress of existence and events.", "Do you have time for a quick chat?", "Bạn có thời gian trò chuyện nhanh không?", "A1"),
    ("day", "/deɪ/", "noun", "ngày, ban ngày", "A period of twenty-four hours.", "Have a wonderful day ahead!", "Chúc bạn có một ngày tuyệt vời phía trước!", "A1"),
    ("week", "/wiːk/", "noun", "tuần lễ", "A period of seven days.", "We meet twice a week for practice.", "Chúng tôi gặp nhau hai lần một tuần để luyện tập.", "A1"),
    ("month", "/mʌnθ/", "noun", "tháng", "Each of the twelve named periods into which a year is divided.", "They will move to a new apartment next month.", "Họ sẽ chuyển đến một căn hộ mới vào tháng tới.", "A1"),
    ("year", "/jɪr/", "noun", "năm", "The time taken by a planet to make one revolution around the sun.", "She graduated from university last year.", "Cô ấy tốt nghiệp đại học năm ngoái.", "A1"),
    ("today", "/təˈdeɪ/", "adverb", "hôm nay", "On or in the course of the present day.", "Today is a great day to learn something new.", "Hôm nay là một ngày tuyệt vời để học điều mới.", "A1"),
    ("tomorrow", "/təˈmɔːroʊ/", "adverb", "ngày mai", "On the day after today.", "We have an important exam tomorrow morning.", "Chúng tôi có một bài thi quan trọng vào sáng mai.", "A1"),
    ("yesterday", "/ˈjestərdeɪ/", "adverb", "hôm qua", "On the day before today.", "I saw him at the library yesterday.", "Tôi thấy anh ấy ở thư viện hôm qua.", "A1"),
    ("morning", "/ˈmɔːrnɪŋ/", "noun", "buổi sáng", "The period of time between midnight and noon.", "I love drinking warm tea in the morning.", "Tôi thích uống trà ấm vào buổi sáng.", "A1"),
    ("afternoon", "/ˌæftərˈnuːn/", "noun", "buổi chiều", "The time from noon or lunchtime to evening.", "Let's meet in the afternoon after two o'clock.", "Hãy gặp nhau vào buổi chiều sau hai giờ nhé.", "A1"),
    ("evening", "/ˈiːvnɪŋ/", "noun", "buổi tối", "The period of time at the end of the day.", "They enjoy walking together in the evening.", "Họ thích cùng nhau đi dạo vào buổi tối.", "A1"),
    ("night", "/naɪt/", "noun", "ban đêm", "The period of darkness in each twenty-four hours.", "Good night and sweet dreams!", "Chúc ngủ ngon và có những giấc mơ đẹp!", "A1"),
    ("hour", "/ˈaʊər/", "noun", "tiếng, giờ đồng hồ", "A period of sixty minutes.", "The meeting lasted for more than an hour.", "Cuộc họp kéo dài hơn một tiếng đồng hồ.", "A1"),
    ("minute", "/ˈmɪnɪt/", "noun", "phút", "A period of sixty seconds.", "Wait for me for five minutes, please.", "Làm ơn đợi tôi năm phút nhé.", "A1"),

    # Food & Dining
    ("food", "/fuːd/", "noun", "thức ăn, thực phẩm", "Any nutritious substance that people or animals eat or drink.", "Healthy food gives you more energy throughout the day.", "Thức ăn lành mạnh mang lại cho bạn nhiều năng lượng hơn trong suốt cả ngày.", "A1"),
    ("drink", "/drɪŋk/", "verb", "uống; đồ uống", "To take a liquid into the mouth and swallow.", "Remember to drink enough water every day.", "Hãy nhớ uống đủ nước mỗi ngày.", "A1"),
    ("water", "/ˈwɔːtər/", "noun", "nước", "A colorless, transparent, odorless liquid.", "Can I have a glass of cold water, please?", "Làm ơn cho tôi một ly nước lạnh được không?", "A1"),
    ("coffee", "/ˈkɔːfi/", "noun", "cà phê", "A hot drink made from the roasted and ground seeds of coffee beans.", "I start every morning with a cup of black coffee.", "Tôi bắt đầu mỗi buổi sáng với một tách cà phê đen.", "A1"),
    ("tea", "/tiː/", "noun", "trà, chè", "A hot drink made by infusing dried crushed tea leaves in boiling water.", "Green tea is very good for your health.", "Trà xanh rất tốt cho sức khỏe của bạn.", "A1"),
    ("milk", "/mɪlk/", "noun", "sữa", "An opaque white fluid rich in fat and protein.", "Children should drink milk to build strong bones.", "Trẻ em nên uống sữa để phát triển xương chắc khỏe.", "A1"),
    ("bread", "/bred/", "noun", "bánh mì", "Food made of flour, water, and yeast or another leavening agent.", "There is freshly baked bread on the kitchen counter.", "Có bánh mì vừa nướng thơm phức trên quầy bếp.", "A1"),
    ("rice", "/raɪs/", "noun", "cơm, gạo", "Grains of a cereal grass used as food.", "Rice is the main staple food in Vietnam.", "Cơm là lương thực chính ở Việt Nam.", "A1"),
    ("apple", "/ˈæpl/", "noun", "quả táo", "The round fruit of a tree of the rose family.", "An apple a day keeps the doctor away.", "Mỗi ngày ăn một quả táo giúp tránh xa bác sĩ.", "A1"),
    ("banana", "/bəˈnænə/", "noun", "quả chuối", "A long curved fruit which grows in clusters.", "Bananas are rich in potassium and vitamins.", "Chuối rất giàu kali và các loại vitamin.", "A1"),
    ("orange", "/ˈɔːrɪndʒ/", "noun", "quả cam, màu cam", "A round juicy citrus fruit with a tough bright reddish-yellow rind.", "Fresh orange juice is full of vitamin C.", "Nước cam tươi chứa rất nhiều vitamin C.", "A1"),
    ("meat", "/miːt/", "noun", "thịt", "The flesh of an animal as food.", "He decided to eat less red meat for his heart health.", "Anh ấy quyết định ăn ít thịt đỏ hơn vì sức khỏe tim mạch.", "A1"),
    ("fish", "/fɪʃ/", "noun", "cá", "A limbless cold-blooded vertebrate animal with gills and fins.", "Eating fish twice a week provides essential omega-3 fatty acids.", "Ăn cá hai lần một tuần cung cấp axit béo omega-3 thiết yếu.", "A1"),
    ("egg", "/eɡ/", "noun", "trứng", "An oval or round object laid by a female bird or reptile.", "Boiled eggs are a quick and nutritious breakfast.", "Trứng luộc là bữa sáng nhanh gọn và bổ dưỡng.", "A1"),
    ("vegetable", "/ˈvedʒtəbl/", "noun", "rau củ", "A plant or part of a plant used as food.", "Eat plenty of green vegetables every day.", "Hãy ăn nhiều rau xanh mỗi ngày.", "A1"),
    ("fruit", "/fruːt/", "noun", "hoa quả, trái cây", "The sweet and fleshy product of a tree or other plant.", "Fresh fruit is a healthy alternative to sugary snacks.", "Trái cây tươi là sự thay thế lành mạnh cho đồ ăn vặt nhiều đường.", "A1"),
    ("restaurant", "/ˈrestrɑːnt/", "noun", "nhà hàng, quán ăn", "A place where people pay to sit and eat meals.", "We booked a table at an Italian restaurant for dinner.", "Chúng tôi đã đặt bàn tại một nhà hàng Ý cho bữa tối.", "A1"),
    ("breakfast", "/ˈbrekfəst/", "noun", "bữa sáng", "A meal eaten in the morning.", "Breakfast is often considered the most important meal of the day.", "Bữa sáng thường được coi là bữa ăn quan trọng nhất trong ngày.", "A1"),
    ("lunch", "/lʌntʃ/", "noun", "bữa trưa", "A meal eaten in the middle of the day.", "They met for a quick business lunch near the office.", "Họ đã gặp nhau để ăn bữa trưa công việc nhanh gần văn phòng.", "A1"),
    ("dinner", "/ˈdɪnər/", "noun", "bữa tối", "The main meal of the day, taken either around midday or in the evening.", "We cooked a delicious dinner together tonight.", "Tối nay chúng tôi đã cùng nhau nấu một bữa tối rất ngon.", "A1"),
    ("delicious", "/dɪˈlɪʃəs/", "adjective", "ngon miệng, thơm ngon", "Highly pleasant to the taste.", "The soup is warm and absolutely delicious.", "Món súp này vừa ấm nóng vừa vô cùng thơm ngon.", "A1"),

    # Places & Travel
    ("house", "/haʊs/", "noun", "ngôi nhà", "A building for human habitation.", "They live in a beautiful house near the river.", "Họ sống trong một ngôi nhà xinh đẹp gần dòng sông.", "A1"),
    ("home", "/hoʊm/", "noun", "tổ ấm, nhà", "The place where one lives permanently.", "There is no place like home.", "Không có nơi nào bằng mái ấm gia đình.", "A1"),
    ("room", "/ruːm/", "noun", "căn phòng", "Space that can be occupied in a building.", "Her bedroom has a large window facing east.", "Phòng ngủ của cô ấy có một cửa sổ lớn hướng về phía đông.", "A1"),
    ("school", "/skuːl/", "noun", "trường học", "An institution for educating children.", "The children walk to school every morning.", "Bọn trẻ đi bộ đến trường mỗi buổi sáng.", "A1"),
    ("university", "/ˌjuːnɪˈvɜːrsəti/", "noun", "trường đại học", "A high-level educational institution.", "He was accepted into a prestigious university.", "Anh ấy đã được nhận vào một trường đại học danh tiếng.", "A2"),
    ("city", "/ˈsɪti/", "noun", "thành phố", "A large town.", "Da Nang is a vibrant coastal city.", "Đà Nẵng là một thành phố biển đầy sôi động.", "A1"),
    ("country", "/ˈkʌntri/", "noun", "đất nước, quốc gia", "A nation with its own government.", "Vietnam is a peaceful and beautiful country.", "Việt Nam là một đất nước hòa bình và tươi đẹp.", "A1"),
    ("world", "/wɜːrld/", "noun", "thế giới", "The earth, together with all of its countries and peoples.", "Learning English opens doors to the whole world.", "Học tiếng Anh mở ra cánh cửa đến với toàn thế giới.", "A1"),
    ("hotel", "/hoʊˈtel/", "noun", "khách sạn", "An establishment providing accommodation, meals, and other services.", "We stayed at a five-star hotel by the sea.", "Chúng tôi đã ở tại một khách sạn năm sao cạnh biển.", "A1"),
    ("station", "/ˈsteɪʃn/", "noun", "nhà ga, trạm xe", "A regular stopping place on a public transportation route.", "The train station is within walking distance.", "Ga xe lửa nằm trong khoảng cách đi bộ được.", "A1"),
    ("airport", "/ˈerpɔːrt/", "noun", "sân bay, phi trường", "A complex of runways and buildings for the takeoff, landing, and maintenance of aircraft.", "We arrived at the airport two hours before departure.", "Chúng tôi đã đến sân bay hai tiếng trước giờ khởi hành.", "A1"),
    ("road", "/roʊd/", "noun", "con đường, lộ", "A wide way leading from one place to another.", "The road through the countryside was peaceful and scenic.", "Con đường băng qua vùng nông thôn thật yên bình và đẹp mắt.", "A1"),
    ("street", "/striːt/", "noun", "đường phố", "A public road in a city or town.", "There are many lovely cafes along this street.", "Có rất nhiều quán cà phê đáng yêu dọc theo con phố này.", "A1"),
    ("car", "/kɑːr/", "noun", "xe ô tô", "A four-wheeled road vehicle powered by an engine.", "He bought an electric car to save fuel.", "Anh ấy đã mua một chiếc xe điện để tiết kiệm nhiên liệu.", "A1"),
    ("bus", "/bʌs/", "noun", "xe buýt", "A large motor vehicle carrying passengers by road.", "Taking the bus helps reduce urban traffic congestion.", "Đi xe buýt giúp giảm bớt ùn tắc giao thông đô thị.", "A1"),
    ("train", "/treɪn/", "noun", "tàu hỏa, xe lửa", "A series of connected railway carriages or wagons moved by a locomotive.", "Traveling by train allows you to enjoy the landscape.", "Đi du lịch bằng tàu hỏa cho phép bạn ngắm nhìn phong cảnh.", "A1"),
    ("book", "/bʊk/", "noun", "cuốn sách", "A written or printed work consisting of pages glued together.", "Reading books expands your vocabulary and imagination.", "Đọc sách giúp mở rộng vốn từ vựng và trí tưởng tượng của bạn.", "A1"),
    ("computer", "/kəmˈpjuːtər/", "noun", "máy vi tính", "An electronic device for storing and processing data.", "She uses her computer for coding and graphic design.", "Cô ấy dùng máy vi tính để lập trình và thiết kế đồ họa.", "A1"),
    ("phone", "/foʊn/", "noun", "điện thoại", "A telephone or smartphone.", "Please silence your phone during the presentation.", "Làm ơn để điện thoại ở chế độ im lặng trong suốt buổi thuyết trình.", "A1"),

    # Common Verbs (Oxford Top 50 Action Verbs)
    ("be", "/biː/", "verb", "thì, là, ở", "Exist; occur; have a specified state.", "Be confident when you speak English.", "Hãy tự tin khi bạn nói tiếng Anh.", "A1"),
    ("have", "/hæv/", "verb", "có, sở hữu", "Possess, own, or hold.", "I have many goals I want to achieve this year.", "Tôi có nhiều mục tiêu muốn đạt được trong năm nay.", "A1"),
    ("do", "/duː/", "verb", "làm, thực hiện", "Perform an action, the precise nature of which is often unspecified.", "Do your best and never give up.", "Hãy làm hết sức mình và đừng bao giờ bỏ cuộc.", "A1"),
    ("say", "/seɪ/", "verb", "nói rằng, phát biểu", "Utter words so as to convey information.", "Can you say that again more slowly?", "Bạn có thể nói lại điều đó chậm hơn một chút được không?", "A1"),
    ("go", "/ɡoʊ/", "verb", "đi, di chuyển", "Move from one place to another.", "Let's go for a walk in the park.", "Chúng ta hãy đi dạo một lát trong công viên nhé.", "A1"),
    ("get", "/ɡet/", "verb", "lấy, nhận được, trở nên", "Come to have or hold something; receive.", "She worked hard to get a promotion.", "Cô ấy đã nỗ lực làm việc để nhận được sự thăng chức.", "A1"),
    ("make", "/meɪk/", "verb", "làm, tạo ra", "Form by putting parts together or combining substances.", "Mistakes make you stronger if you learn from them.", "Những sai lầm giúp bạn mạnh mẽ hơn nếu bạn học hỏi từ chúng.", "A1"),
    ("know", "/noʊ/", "verb", "biết, hiểu biết", "Be aware of through observation, inquiry, or information.", "Do you know how to solve this math problem?", "Bạn có biết cách giải bài toán này không?", "A1"),
    ("think", "/θɪŋk/", "verb", "nghĩ, suy nghĩ", "Have a particular opinion, belief, or idea about someone or something.", "I think critical thinking is an essential skill.", "Tôi nghĩ tư duy phản biện là một kỹ năng thiết yếu.", "A1"),
    ("take", "/teɪk/", "verb", "cầm, lấy, mang theo, tốn (thời gian)", "Lay hold of something with one's hands; reach for and hold.", "Take your time to understand each concept thoroughly.", "Hãy dành đủ thời gian để hiểu cặn kẽ từng khái niệm.", "A1"),
    ("see", "/siː/", "verb", "nhìn thấy, hiểu", "Perceive with the eyes; discern visually.", "I can see a significant improvement in your pronunciation.", "Tôi có thể thấy sự tiến bộ rõ rệt trong phát âm của bạn.", "A1"),
    ("come", "/kʌm/", "verb", "đến, tới", "Move or travel toward or into a place thought of as near.", "Feel free to come and ask questions anytime.", "Cứ tự nhiên đến và đặt câu hỏi bất cứ lúc nào nhé.", "A1"),
    ("want", "/wɑːnt/", "verb", "muốn", "Have a desire to possess or do something.", "I want to speak fluent English with confidence.", "Tôi muốn nói tiếng Anh lưu loát với sự tự tin.", "A1"),
    ("look", "/lʊk/", "verb", "nhìn, trông có vẻ", "Direct one's gaze toward someone or something.", "Look at this chart to see our quarterly growth.", "Hãy nhìn vào biểu đồ này để thấy mức tăng trưởng quý của chúng ta.", "A1"),
    ("use", "/juːz/", "verb", "sử dụng, dùng", "Take, hold, or deploy as a means of accomplishing a purpose.", "We use artificial intelligence to support personalized learning.", "Chúng tôi sử dụng trí tuệ nhân tạo để hỗ trợ học tập cá nhân hóa.", "A1"),
    ("find", "/faɪnd/", "verb", "tìm thấy, nhận ra", "Discover or perceive by chance or unexpectedly.", "It is easy to find useful resources online.", "Rất dễ dàng để tìm thấy các tài liệu hữu ích trên mạng.", "A1"),
    ("give", "/ɡɪv/", "verb", "cho, tặng, đưa cho", "Freely transfer the possession of something to someone.", "Could you give me some constructive feedback?", "Bạn có thể cho tôi vài lời góp ý mang tính xây dựng được không?", "A1"),
    ("tell", "/tel/", "verb", "kể, bảo, nói cho biết", "Communicate information, facts, or news to someone.", "Can you tell me more about your recent project?", "Bạn có thể kể cho tôi nghe thêm về dự án gần đây của bạn không?", "A1"),
    ("work", "/wɜːrk/", "verb", "làm việc, hoạt động", "Be engaged in physical or mental activity in order to achieve a result.", "They work collaboratively to deliver great software.", "Họ làm việc hợp tác cùng nhau để tạo ra phần mềm tuyệt vời.", "A1"),
    ("call", "/kɔːl/", "verb", "gọi điện, gọi tên", "Give a specified name to; contact by phone.", "I will call you as soon as the meeting finishes.", "Tôi sẽ gọi cho bạn ngay khi cuộc họp kết thúc.", "A1"),
    ("try", "/traɪ/", "verb", "thử, cố gắng", "Make an attempt or effort to do something.", "Always try your best even when challenges arise.", "Hãy luôn nỗ lực hết mình ngay cả khi khó khăn xuất hiện.", "A1"),
    ("ask", "/æsk/", "verb", "hỏi, yêu cầu", "Say something in order to obtain an answer or some information.", "Do not hesitate to ask if you have any questions.", "Đừng ngần ngại hỏi nếu bạn có bất kỳ thắc mắc nào.", "A1"),
    ("need", "/niːd/", "verb", "cần, cần thiết", "Require something because it is essential or very important.", "We need more time to prepare the presentation.", "Chúng tôi cần thêm thời gian để chuẩn bị bài thuyết trình.", "A1"),
    ("feel", "/fiːl/", "verb", "cảm thấy, cảm giác", "Experience an emotion or physical sensation.", "I feel energetic and ready to study today.", "Hôm nay tôi cảm thấy tràn đầy năng lượng và sẵn sàng học tập.", "A1"),
    ("become", "/bɪˈkʌm/", "verb", "trở thành, trở nên", "Begin to be; grow into.", "With daily practice, you will become fluent in English.", "Với sự luyện tập hàng ngày, bạn sẽ trở nên lưu loát tiếng Anh.", "A2"),
    ("leave", "/liːv/", "verb", "rời khỏi, để lại", "Go away from; depart.", "The flight will leave in thirty minutes.", "Chuyến bay sẽ cất cánh trong vòng ba mươi phút nữa.", "A2"),
    ("put", "/pʊt/", "verb", "đặt, để", "Move to or place in a particular position.", "Please put the dictionary back on the shelf.", "Làm ơn đặt cuốn từ điển lại trên giá sách.", "A1"),
    ("mean", "/miːn/", "verb", "có nghĩa là, ám chỉ", "Intend to convey, indicate, or refer to.", "What does this new vocabulary word mean?", "Từ vựng mới này có nghĩa là gì vậy?", "A1"),
    ("keep", "/kiːp/", "verb", "giữ, duy trì", "Have or retain possession of.", "Keep up the good work and stay motivated!", "Hãy tiếp tục phát huy phong độ tốt và giữ vững động lực nhé!", "A2"),
    ("let", "/let/", "verb", "để cho, cho phép", "Not prevent or forbid; allow.", "Let me explain how this function operates.", "Hãy để tôi giải thích cách hàm này hoạt động.", "A1"),
    ("begin", "/bɪˈɡɪn/", "verb", "bắt đầu, khởi đầu", "Start; perform or undergo the first part of an action.", "The webinar will begin promptly at eight o'clock.", "Buổi hội thảo trực tuyến sẽ bắt đầu đúng tám giờ.", "A1"),
    ("seem", "/siːm/", "verb", "dường như, có vẻ", "Give the impression of having a specified quality.", "This grammar rule seems complicated at first glance.", "Quy tắc ngữ pháp này thoạt nhìn có vẻ phức tạp.", "A2"),
    ("help", "/help/", "verb", "giúp đỡ, hỗ trợ", "Make it easier for someone to do something.", "Flashcards help learners memorize words more effectively.", "Thẻ flashcard giúp người học ghi nhớ từ vựng hiệu quả hơn.", "A1"),
    ("talk", "/tɔːk/", "verb", "nói chuyện, trò chuyện", "Speak in order to give information or express ideas.", "We need to talk about the project schedule.", "Chúng ta cần nói chuyện về tiến độ dự án.", "A1"),
    ("turn", "/tɜːrn/", "verb", "quay, xoay, rẽ", "Move in a circular direction wholly or partly around an axis.", "Turn left at the next intersection.", "Hãy rẽ trái ở ngã tư tiếp theo.", "A1"),
    ("start", "/stɑːrt/", "verb", "bắt đầu, xuất phát", "Begin doing something.", "She decided to start learning a new language.", "Cô ấy đã quyết định bắt đầu học một ngôn ngữ mới.", "A1"),
    ("show", "/ʃoʊ/", "verb", "cho thấy, thể hiện, trình bày", "Allow or cause to be visible.", "The statistics show a steady increase in users.", "Số liệu thống kê cho thấy sự gia tăng đều đặn về số người dùng.", "A1"),
    ("hear", "/hɪr/", "verb", "nghe, nghe thấy", "Perceive with the ear the sound made by someone or something.", "Listen carefully so that you can hear every sound.", "Hãy lắng nghe thật kỹ để bạn có thể nghe rõ từng âm thanh.", "A1"),
    ("play", "/pleɪ/", "verb", "chơi (thể thao, nhạc cụ, trò chơi)", "Engage in activity for enjoyment and recreation.", "Playing badminton keeps me healthy and relaxed.", "Chơi cầu lông giúp tôi khỏe mạnh và thư giãn.", "A1"),
    ("run", "/rʌn/", "verb", "chạy, điều hành", "Move at a speed faster than a walk.", "He runs five kilometers every single morning.", "Anh ấy chạy năm cây số vào mỗi buổi sáng.", "A1"),
    ("move", "/muːv/", "verb", "di chuyển, cử động", "Go in a specified direction or manner.", "Please move your seat closer to the whiteboard.", "Làm ơn di chuyển ghế của bạn lại gần bảng trắng hơn.", "A1"),
    ("like", "/laɪk/", "verb", "thích, ưa chuộng", "Feel affection for; enjoy.", "I like practicing English speaking with AI.", "Tôi thích luyện nói tiếng Anh cùng với AI.", "A1"),
    ("live", "/lɪv/", "verb", "sống, sinh sống", "Remain alive; make one's home in a particular place.", "They live in a quiet and green neighborhood.", "Họ sống trong một khu dân cư yên tĩnh và nhiều cây xanh.", "A1"),
    ("believe", "/bɪˈliːv/", "verb", "tin tưởng, tin rằng", "Accept that something is true, especially without proof.", "I believe that persistence leads to success.", "Tôi tin rằng sự kiên trì chắc chắn dẫn đến thành công.", "A2"),
    ("hold", "/hoʊld/", "verb", "cầm, nắm, tổ chức", "Grasp, carry, or support with one's hands.", "The university will hold an international conference.", "Trường đại học sẽ tổ chức một hội nghị quốc tế.", "A2"),
    ("bring", "/brɪŋ/", "verb", "mang lại, đem theo", "Take or go with someone or something to a place.", "Please bring your laptop to tomorrow's workshop.", "Làm ơn mang theo máy tính xách tay của bạn đến buổi hội thảo ngày mai.", "A1"),
    ("happen", "/ˈhæpən/", "verb", "xảy ra, diễn ra", "Take place; occur.", "Unexpected opportunities often happen when you least expect them.", "Những cơ hội bất ngờ thường diễn ra khi bạn ít trông đợi nhất.", "A2"),
    ("write", "/raɪt/", "verb", "viết", "Mark on a surface with a pen, pencil, or other implement.", "Try to write a short journal entry every evening.", "Hãy cố gắng viết một đoạn nhật ký ngắn vào mỗi buổi tối.", "A1"),
    ("provide", "/prəˈvaɪd/", "verb", "cung cấp, chu cấp", "Make available for use; supply.", "Our platform provides instant phonetic feedback.", "Nền tảng của chúng tôi cung cấp phản hồi ngữ âm ngay tức thì.", "A2"),
    ("sit", "/sɪt/", "verb", "ngồi", "Adopt or be in a position in which one's weight is supported by one's buttocks.", "Please sit down and make yourself comfortable.", "Xin mời ngồi xuống và cứ tự nhiên như ở nhà.", "A1"),
    ("stand", "/stænd/", "verb", "đứng", "Have or maintain an upright position, supported by one's feet.", "All attendees stood up to applaud the speaker.", "Tất cả người tham dự đã đứng dậy để vỗ tay khen ngợi diễn giả.", "A1"),
    ("lose", "/luːz/", "verb", "mất, đánh mất, thua", "Be deprived of or cease to have or retain.", "Do not lose hope when facing difficult challenges.", "Đừng đánh mất hy vọng khi đối mặt với những thử thách cam go.", "A2"),
    ("pay", "/peɪ/", "verb", "thanh toán, trả tiền", "Give someone money that is due for work done or goods received.", "You can pay by credit card or mobile banking.", "Bạn có thể thanh toán bằng thẻ tín dụng hoặc chuyển khoản ngân hàng.", "A1"),
    ("meet", "/miːt/", "verb", "gặp gỡ, làm quen", "Arrange or happen to come into the presence or company of someone.", "Nice to meet you! My name is Linh.", "Rất vui được gặp bạn! Tên tôi là Linh.", "A1"),
    ("include", "/ɪnˈkluːd/", "verb", "bao gồm, kèm theo", "Comprise or contain as part of a whole.", "The package includes accommodation and daily breakfast.", "Gói dịch vụ bao gồm phòng ở và bữa ăn sáng hàng ngày.", "A2"),
    ("continue", "/kənˈtɪnjuː/", "verb", "tiếp tục, duy trì", "Persist in an activity or process.", "Continue practicing daily to maintain your skills.", "Hãy tiếp tục luyện tập hàng ngày để duy trì kỹ năng của bạn.", "A2"),
    ("set", "/set/", "verb", "thiết lập, cài đặt", "Put, lay, or stand in a specified place or position.", "Set clear and realistic goals for your English learning.", "Hãy thiết lập những mục tiêu rõ ràng và thực tế cho việc học tiếng Anh.", "A2"),
    ("learn", "/lɜːrn/", "verb", "học, học hỏi", "Gain or acquire knowledge of or skill in something.", "Learning a language is an exciting lifelong journey.", "Học một ngôn ngữ là một hành trình thú vị suốt đời.", "A1"),
    ("change", "/tʃeɪndʒ/", "verb", "thay đổi, đổi mới", "Make or become different.", "Small daily habits can change your life completely.", "Những thói quen nhỏ hàng ngày có thể thay đổi hoàn toàn cuộc sống của bạn.", "A2"),
    ("understand", "/ˌʌndərˈstænd/", "verb", "hiểu, thấu hiểu", "Perceive the intended meaning of words, a language, or a speaker.", "I understand the concept much better after your explanation.", "Tôi hiểu khái niệm này rõ ràng hơn nhiều sau lời giải thích của bạn.", "A1"),
    ("watch", "/wɑːtʃ/", "verb", "xem, theo dõi", "Look at or observe attentively over a period of time.", "Watching movies with English subtitles improves listening skills.", "Xem phim với phụ đề tiếng Anh giúp nâng cao kỹ năng nghe.", "A1"),
    ("follow", "/ˈfɑːloʊ/", "verb", "làm theo, đi theo, theo dõi", "Move behind in the same direction; adhere to.", "Please follow the instructions on the screen.", "Làm ơn hãy làm theo các hướng dẫn trên màn hình.", "A2"),
    ("stop", "/stɑːp/", "verb", "dừng lại, ngừng", "Come to an end; cease to happen.", "Never stop learning because life never stops teaching.", "Đừng bao giờ ngừng học hỏi vì cuộc sống không bao giờ ngừng giảng dạy.", "A1"),
    ("create", "/kriˈeɪt/", "verb", "tạo ra, sáng tạo", "Bring something into existence.", "Creativity enables engineers to create innovative software.", "Sự sáng tạo giúp các kỹ sư tạo ra phần mềm đổi mới.", "A2"),
    ("speak", "/spiːk/", "verb", "nói, phát biểu", "Say something in order to convey information.", "Practice speaking aloud every day to build confidence.", "Hãy luyện nói to thành tiếng mỗi ngày để tạo sự tự tin.", "A1"),
    ("read", "/riːd/", "verb", "đọc", "Look at and comprehend the meaning of written matter.", "She reads English articles to broaden her worldview.", "Cô ấy đọc các bài báo tiếng Anh để mở rộng thế giới quan.", "A1"),
    ("study", "/ˈstʌdi/", "verb", "học tập, nghiên cứu", "Devote time and attention to acquiring knowledge on an academic subject.", "They study English together in the university library.", "Họ cùng nhau học tiếng Anh trong thư viện trường đại học.", "A1"),

    # Common Adjectives (Oxford Core)
    ("good", "/ɡʊd/", "adjective", "tốt, hay, giỏi", "To be desired or approved of; of high quality.", "Consistent practice is the key to good pronunciation.", "Luyện tập đều đặn là chìa khóa để có phát âm tốt.", "A1"),
    ("new", "/nuː/", "adjective", "mới, mới mẻ", "Not existing before; made, introduced, or discovered recently.", "Welcome to your new English learning journey!", "Chào mừng bạn đến với hành trình học tiếng Anh mới!", "A1"),
    ("great", "/ɡreɪt/", "adjective", "tuyệt vời, to lớn", "Of an extent, amount, or intensity considerably above the normal.", "You did a great job on today's speaking test!", "Bạn đã làm một bài thi nói rất tuyệt vời hôm nay!", "A1"),
    ("important", "/ɪmˈpɔːrtnt/", "adjective", "quan trọng, cốt yếu", "Of great significance or value.", "Pronunciation accuracy is extremely important in communication.", "Độ chuẩn xác trong phát âm cực kỳ quan trọng trong giao tiếp.", "A2"),
    ("different", "/ˈdɪfrənt/", "adjective", "khác nhau, khác biệt", "Not the same as another or each other.", "Each person learns at a different pace.", "Mỗi người học với một tốc độ khác nhau.", "A1"),
    ("large", "/lɑːrdʒ/", "adjective", "lớn, rộng lớn", "Of considerable or relatively great size, extent, or capacity.", "They built a large community of English learners.", "Họ đã xây dựng một cộng đồng người học tiếng Anh lớn mạnh.", "A1"),
    ("small", "/smɔːl/", "adjective", "nhỏ, bé", "Of a size that is less than normal or usual.", "Small steps taken daily lead to giant leaps.", "Những bước tiến nhỏ mỗi ngày sẽ dẫn đến những bước nhảy vọt.", "A1"),
    ("easy", "/ˈiːzi/", "adjective", "dễ dàng, đơn giản", "Achieved without great effort; presenting few difficulties.", "This exercise is easy enough for beginners.", "Bài tập này đủ dễ dàng cho người mới bắt đầu.", "A1"),
    ("hard", "/hɑːrd/", "adjective", "khó khăn, chăm chỉ", "Requiring a great deal of endurance or effort.", "Nothing is impossible if you work hard.", "Không có gì là không thể nếu bạn chăm chỉ nỗ lực.", "A1"),
    ("clear", "/klɪr/", "adjective", "rõ ràng, trong trẻo", "Easy to perceive, understand, or interpret.", "Speak with a clear voice so everyone can understand you.", "Hãy nói với giọng rõ ràng để mọi người đều có thể hiểu bạn.", "A2"),
    ("strong", "/strɔːŋ/", "adjective", "mạnh mẽ, vững chắc", "Having the power to perform physically demanding tasks.", "A strong vocabulary base gives you confidence in conversation.", "Nền tảng từ vựng vững chắc giúp bạn tự tin trong hội thoại.", "A1"),
    ("fast", "/fæst/", "adjective", "nhanh, mau lẹ", "Moving or capable of moving at high speed.", "Instant feedback enables fast learning and improvement.", "Phản hồi tức thì giúp việc học và tiến bộ trở nên nhanh chóng.", "A1"),
    ("slow", "/sloʊ/", "adjective", "chậm, từ từ", "Moving or operating, or designed to do so, only at a low speed.", "It is okay to speak slowly and pronounce clearly.", "Nói chậm và phát âm rõ ràng hoàn toàn là điều rất tốt.", "A1"),
    ("happy", "/ˈhæpi/", "adjective", "vui vẻ, hạnh phúc", "Feeling or showing pleasure or contentment.", "I am happy to see you making progress every day.", "Tôi rất vui khi thấy bạn tiến bộ mỗi ngày.", "A1"),
    ("beautiful", "/ˈbjuːtɪfl/", "adjective", "xinh đẹp, đẹp đẽ", "Pleasing the senses or mind aesthetically.", "Vietnam has many beautiful beaches and landscapes.", "Việt Nam có rất nhiều bãi biển và danh lam thắng cảnh tươi đẹp.", "A1"),
    ("simple", "/ˈsɪmpl/", "adjective", "đơn giản, dễ hiểu", "Easily understood or done; presenting no difficulty.", "Keep your sentence structure simple and natural.", "Hãy giữ cho cấu trúc câu của bạn đơn giản và tự nhiên.", "A2"),
    ("clean", "/kliːn/", "adjective", "sạch sẽ, gọn gàng", "Free from dirt, marks, or stains.", "Please keep the workspace clean and organized.", "Làm ơn hãy giữ không gian làm việc sạch sẽ và ngăn nắp.", "A1"),

    # Numbers & Quantities
    ("one", "/wʌn/", "number", "số một", "The lowest cardinal number; 1.", "One step at a time leads to success.", "Từng bước một sẽ dẫn tới thành công.", "A1"),
    ("two", "/tuː/", "number", "số hai", "A cardinal number; 2.", "I have two close friends at work.", "Tôi có hai người bạn thân ở chỗ làm.", "A1"),
    ("three", "/θriː/", "number", "số ba", "A cardinal number; 3.", "We will take a three-day holiday.", "Chúng tôi sẽ có một kỳ nghỉ ba ngày.", "A1"),
    ("four", "/fɔːr/", "number", "số bốn", "A cardinal number; 4.", "There are four seasons in a year.", "Có bốn mùa trong một năm.", "A1"),
    ("five", "/faɪv/", "number", "số năm", "A cardinal number; 5.", "She exercises five days a week.", "Cô ấy tập thể dục năm ngày một tuần.", "A1"),
    ("six", "/sɪks/", "number", "số sáu", "A cardinal number; 6.", "The shop opens at six in the morning.", "Cửa hàng mở cửa lúc sáu giờ sáng.", "A1"),
    ("seven", "/ˈsevn/", "number", "số bảy", "A cardinal number; 7.", "There are seven days in a week.", "Có bảy ngày trong một tuần.", "A1"),
    ("eight", "/eɪt/", "number", "số tám", "A cardinal number; 8.", "Adults typically need eight hours of sleep.", "Người lớn thường cần ngủ tám tiếng mỗi ngày.", "A1"),
    ("nine", "/naɪn/", "number", "số chín", "A cardinal number; 9.", "The bus arrives at nine sharp.", "Xe buýt đến đúng chín giờ.", "A1"),
    ("ten", "/ten/", "number", "số mười", "A cardinal number; 10.", "He counted from one to ten slowly.", "Anh ấy đếm từ một đến mười một cách chậm rãi.", "A1"),
    ("hundred", "/ˈhʌndrəd/", "number", "một trăm", "The number equivalent to ten tens; 100.", "Over a hundred people attended the seminar.", "Hơn một trăm người đã tham dự buổi hội thảo.", "A1"),
    ("thousand", "/ˈθaʊznd/", "number", "một nghìn", "The number equivalent to ten hundreds; 1,000.", "He memorized two thousand English words.", "Anh ấy đã ghi nhớ hai nghìn từ tiếng Anh.", "A2"),

    # Colors
    ("red", "/red/", "adjective", "màu đỏ", "Of a color at the end of the spectrum next to orange.", "Roses are red and very fragrant.", "Hoa hồng có màu đỏ và rất thơm.", "A1"),
    ("blue", "/bluː/", "adjective", "màu xanh da trời, xanh lam", "Of a color intermediate between green and violet.", "The sky is clear and blue today.", "Bầu trời hôm nay quang đãng và xanh ngắt.", "A1"),
    ("green", "/ɡriːn/", "adjective", "màu xanh lá cây", "Of the color between blue and yellow in the spectrum.", "The trees turn green in the spring.", "Cây cối chuyển sang màu xanh lá vào mùa xuân.", "A1"),
    ("yellow", "/ˈjeloʊ/", "adjective", "màu vàng", "Of the color between green and orange.", "The sunflowers have bright yellow petals.", "Những bông hoa hướng dương có cánh màu vàng tươi.", "A1"),
    ("black", "/blæk/", "adjective", "màu đen", "Of the very darkest color owing to the absence or absorption of light.", "He wore a sharp black suit to the interview.", "Anh ấy mặc một bộ vest đen lịch lãm đến buổi phỏng vấn.", "A1"),
    ("white", "/waɪt/", "adjective", "màu trắng", "Of the color of milk or fresh snow.", "The clouds looked like fluffy white cotton.", "Những đám mây trông như những cục bông trắng xốp.", "A1"),

    # Weather, Nature & Animals
    ("weather", "/ˈweðər/", "noun", "thời tiết", "The state of the atmosphere at a place and time.", "The weather is lovely for a picnic today.", "Thời tiết hôm nay rất đẹp cho một buổi dã ngoại.", "A1"),
    ("sun", "/sʌn/", "noun", "mặt trời", "The star around which the earth orbits.", "The sun rises in the east and sets in the west.", "Mặt trời mọc ở hướng đông và lặn ở hướng tây.", "A1"),
    ("rain", "/reɪn/", "noun", "mưa, cơn mưa", "Moisture condensed from the atmosphere that falls visibly in separate drops.", "I enjoy reading books when it rains outside.", "Tôi thích đọc sách khi ngoài trời đổ mưa.", "A1"),
    ("cloud", "/klaʊd/", "noun", "mây, đám mây", "A visible mass of condensed water vapor floating in the atmosphere.", "White clouds drifted gently across the blue sky.", "Những đám mây trắng trôi nhẹ nhàng ngang qua bầu trời xanh.", "A1"),
    ("wind", "/wɪnd/", "noun", "gió", "The perceptible natural movement of the air.", "A cool wind blew from the ocean.", "Một cơn gió mát lạnh thổi vào từ đại dương.", "A1"),
    ("sky", "/skaɪ/", "noun", "bầu trời", "The region of the atmosphere and outer space seen from the earth.", "Stars twinkled brightly in the dark night sky.", "Những vì sao lấp lánh rực rỡ trên bầu trời đêm đen.", "A1"),
    ("sea", "/siː/", "noun", "biển, đại dương", "The expanse of salt water that covers most of the earth's surface.", "We swam in the calm blue sea all afternoon.", "Chúng tôi bơi trong làn nước biển xanh êm ả suốt buổi chiều.", "A1"),
    ("mountain", "/ˈmaʊntn/", "noun", "núi, ngọn núi", "A large natural elevation of the earth's surface.", "Climbing the mountain was an unforgettable adventure.", "Leo lên ngọn núi đó là một chuyến phiêu lưu khó quên.", "A1"),
    ("river", "/ˈrɪvər/", "noun", "dòng sông, con sông", "A large natural stream of water flowing in a channel to the sea.", "The river flows gently through the ancient town.", "Dòng sông êm đềm chảy qua thị trấn cổ kính.", "A1"),
    ("tree", "/triː/", "noun", "cây cối", "A woody perennial plant, typically having a single stem or trunk.", "Planting trees helps protect the local environment.", "Trồng cây giúp bảo vệ môi trường địa phương.", "A1"),
    ("flower", "/ˈflaʊər/", "noun", "bông hoa", "The seed-bearing part of a plant.", "She received a lovely bouquet of flowers.", "Cô ấy đã nhận được một bó hoa tuyệt đẹp.", "A1"),
    ("animal", "/ˈænɪml/", "noun", "động vật, muông thú", "A living organism that feeds on organic matter.", "Protecting wild animals is vital for biodiversity.", "Bảo vệ động vật hoang dã rất quan trọng đối với đa dạng sinh học.", "A1"),
    ("dog", "/dɔːɡ/", "noun", "con chó", "A domesticated carnivorous mammal.", "Dogs are loyal companions to humans.", "Chó là những người bạn đồng hành trung thành của con người.", "A1"),
    ("cat", "/kæt/", "noun", "con mèo", "A small domesticated carnivorous mammal with soft fur.", "The cat curled up comfortably on the sofa.", "Con mèo cuộn tròn một cách thoải mái trên ghế sofa.", "A1"),
    ("bird", "/bɜːrd/", "noun", "con chim", "A warm-blooded egg-laying vertebrate distinguished by the possession of feathers, wings, and a beak.", "Early birds sing sweetly in the morning.", "Những chú chim dậy sớm hót líu lo ngọt ngào vào buổi sáng.", "A1"),

    # Technology & Digital
    ("internet", "/ˈɪntərnet/", "noun", "mạng internet", "A global computer network providing a variety of information and communication facilities.", "The internet connects billions of people worldwide.", "Internet kết nối hàng tỷ người trên toàn thế giới.", "A1"),
    ("website", "/ˈwebsaɪt/", "noun", "trang web", "A set of related web pages located under a single domain name.", "Our website provides free English learning tools.", "Trang web của chúng tôi cung cấp các công cụ học tiếng Anh miễn phí.", "A1"),
    ("software", "/ˈsɔːftwer/", "noun", "phần mềm", "The programs and other operating information used by a computer.", "Good software improves user productivity.", "Phần mềm tốt nâng cao năng suất của người dùng.", "A2"),
    ("data", "/ˈdeɪtə/", "noun", "dữ liệu", "Facts and statistics collected together for reference or analysis.", "Data analysis helps us understand learner behavior.", "Phân tích dữ liệu giúp chúng tôi hiểu hành vi của người học.", "A2"),
    ("email", "/ˈiːmeɪl/", "noun", "thư điện tử, email", "Messages distributed by electronic means from one computer user to one or more recipients.", "Please send me an email with the attached document.", "Làm ơn gửi email cho tôi kèm theo tài liệu đính kèm nhé.", "A1"),
    ("password", "/ˈpæswɜːrd/", "noun", "mật khẩu", "A secret word or phrase that must be used to gain admission to a place.", "Create a strong password to protect your account.", "Hãy tạo một mật khẩu mạnh để bảo vệ tài khoản của bạn.", "A1"),
    ("online", "/ˌɑːnˈlaɪn/", "adjective", "trực tuyến", "Controlled by or connected to another computer or to a network.", "Online learning allows students to study from anywhere.", "Học trực tuyến cho phép học sinh học từ bất cứ đâu.", "A1"),
    ("message", "/ˈmesɪdʒ/", "noun", "tin nhắn, thông điệp", "A verbal, written, or recorded communication sent to or left for a recipient.", "I left a voice message on your phone.", "Tôi đã để lại một tin nhắn thoại trên điện thoại của bạn.", "A1"),
    ("screen", "/skriːn/", "noun", "màn hình", "A flat panel or area on an electronic device on which images, data, or other information are displayed.", "Take regular breaks to rest your eyes from the screen.", "Hãy nghỉ giải lao đều đặn để mắt được nghỉ ngơi sau khi nhìn màn hình.", "A1"),
    ("network", "/ˈnetwɜːrk/", "noun", "mạng lưới, kết nối", "A group of interconnected people or things.", "High-speed network access is essential for modern work.", "Truy cập mạng tốc độ cao là điều cần thiết cho công việc hiện đại.", "A2"),

    # Business, Career & Money
    ("money", "/ˈmʌni/", "noun", "tiền bạc", "A current medium of exchange in the form of coins and banknotes.", "Managing money wisely is an important life skill.", "Quản lý tiền bạc thông minh là một kỹ năng sống quan trọng.", "A1"),
    ("price", "/praɪs/", "noun", "giá cả, mức giá", "The amount of money expected, required, or given in payment for something.", "The price of this course is very reasonable.", "Mức giá của khóa học này rất hợp lý.", "A1"),
    ("cost", "/kɔːst/", "noun", "chi phí, giá thành", "An amount that has to be paid or spent to buy or obtain something.", "We evaluated the overall cost of the project.", "Chúng tôi đã đánh giá toàn bộ chi phí của dự án.", "A2"),
    ("buy", "/baɪ/", "verb", "mua", "Obtain in exchange for payment.", "She plans to buy a new laptop for work.", "Cô ấy dự định mua một chiếc máy tính xách tay mới cho công việc.", "A1"),
    ("sell", "/sel/", "verb", "bán", "Give or hand over something in exchange for money.", "They sell fresh organic vegetables at the market.", "Họ bán rau củ hữu cơ tươi ngon tại chợ.", "A1"),
    ("business", "/ˈbɪznəs/", "noun", "kinh doanh, doanh nghiệp", "A person's regular occupation, profession, or trade.", "Starting a business requires dedication and strategy.", "Khởi nghiệp kinh doanh đòi hỏi sự tận tâm và chiến lược.", "A1"),
    ("company", "/ˈkʌmpəni/", "noun", "công ty", "A commercial business.", "He works for an innovative technology company.", "Anh ấy làm việc cho một công ty công nghệ đổi mới sáng tạo.", "A1"),
    ("office", "/ˈɔːfɪs/", "noun", "văn phòng", "A room, set of rooms, or building used as a place for commercial work.", "Our modern office is located in the city center.", "Văn phòng hiện đại của chúng tôi nằm ngay trung tâm thành phố.", "A1"),
    ("meeting", "/ˈmiːtɪŋ/", "noun", "cuộc họp", "An assembly of people for a discussion, especially in a business context.", "We will discuss the launch date during the meeting.", "Chúng tôi sẽ thảo luận về ngày ra mắt trong cuộc họp.", "A1"),
    ("contract", "/ˈkɑːntrækt/", "noun", "hợp đồng", "A written or spoken agreement, especially one concerning employment.", "Both parties signed the employment contract.", "Cả hai bên đã ký vào hợp đồng lao động.", "A2"),
    ("salary", "/ˈsæləri/", "noun", "mức lương", "A fixed regular payment made by an employer to an employee.", "The company offers a competitive salary and great benefits.", "Công ty đưa ra mức lương cạnh tranh và nhiều chế độ đãi ngộ tốt.", "A2"),
    ("interview", "/ˈɪntərvjuː/", "noun", "buổi phỏng vấn", "A meeting of people face to face, especially for consultation or assessment.", "Prepare thoroughly before attending your job interview.", "Hãy chuẩn bị thật kỹ lưỡng trước khi tham gia buổi phỏng vấn xin việc.", "A2"),

    # Health & Emotions
    ("health", "/helθ/", "noun", "sức khỏe", "The state of being free from illness or injury.", "Good health is the greatest wealth.", "Sức khỏe tốt là tài sản quý giá nhất.", "A1"),
    ("healthy", "/ˈhelθi/", "adjective", "khỏe mạnh, lành mạnh", "In good physical or mental condition.", "Eating a balanced diet keeps you healthy and fit.", "Ăn uống cân bằng giúp bạn luôn khỏe mạnh và thon gọn.", "A1"),
    ("doctor", "/ˈdɑːktər/", "noun", "bác sĩ", "A person who is qualified to treat people who are ill.", "The doctor advised him to get plenty of rest.", "Bác sĩ đã khuyên anh ấy nên nghỉ ngơi thật nhiều.", "A1"),
    ("hospital", "/ˈhɑːspɪtl/", "noun", "bệnh viện", "An institution providing medical and surgical treatment and nursing care.", "The city hospital has state-of-the-art medical equipment.", "Bệnh viện thành phố sở hữu trang thiết bị y tế tối tân.", "A1"),
    ("tired", "/ˈtaɪərd/", "adjective", "mệt mỏi", "In need of sleep or rest; weary.", "After a long day of coding, I feel quite tired.", "Sau một ngày dài viết code, tôi cảm thấy khá mệt mỏi.", "A1"),
    ("confident", "/ˈkɑːnfɪdənt/", "adjective", "tự tin", "Feeling or showing confidence in oneself; self-assured.", "Practice until you feel confident speaking in public.", "Hãy luyện tập cho đến khi bạn cảm thấy tự tin nói trước công chúng.", "A2"),
    ("excited", "/ɪkˈsaɪtɪd/", "adjective", "hào hứng, phấn khích", "Very enthusiastic and eager.", "Learners are excited about the new interactive features.", "Học viên rất hào hứng với các tính năng tương tác mới.", "A1"),
    ("love", "/lʌv/", "verb", "yêu thích, yêu thương", "Feel deep affection for; enjoy greatly.", "I love discovering new English idioms and expressions.", "Tôi yêu thích việc khám phá các thành ngữ và cách diễn đạt tiếng Anh mới.", "A1"),
    ("hope", "/hoʊp/", "verb", "hy vọng", "Want something to happen and think that it could happen.", "I hope you enjoy every moment of your learning journey.", "Tôi hy vọng bạn sẽ tận hưởng từng khoảnh khắc trong hành trình học tập của mình.", "A1"),

    # Learning & Language Essentials
    ("language", "/ˈlæŋɡwɪdʒ/", "noun", "ngôn ngữ, tiếng", "The principal method of human communication.", "English is an international language spoken everywhere.", "Tiếng Anh là một ngôn ngữ quốc tế được nói ở khắp mọi nơi.", "A1"),
    ("english", "/ˈɪŋɡlɪʃ/", "noun", "tiếng Anh", "The West Germanic language of England, now widely spoken around the world.", "Practicing English every day will make you fluent.", "Luyện tập tiếng Anh mỗi ngày sẽ giúp bạn trở nên lưu loát.", "A1"),
    ("vocabulary", "/vəˈkæbjəleri/", "noun", "từ vựng", "The body of words used in a particular language.", "Flashcards are a proven tool to build your vocabulary.", "Thẻ flashcard là công cụ đã được kiểm chứng để xây dựng từ vựng.", "A2"),
    ("grammar", "/ˈɡræmər/", "noun", "ngữ pháp", "The whole system and structure of a language.", "Understanding grammar helps you construct accurate sentences.", "Hiểu ngữ pháp giúp bạn xây dựng những câu văn chuẩn xác.", "A2"),
    ("pronunciation", "/prəˌnʌnsiˈeɪʃn/", "noun", "cách phát âm", "The way in which a word is pronounced.", "Listen to native speakers to refine your pronunciation.", "Hãy lắng nghe người bản xứ để trau chuốt cách phát âm của bạn.", "A2"),
    ("listen", "/ˈlɪsn/", "verb", "lắng nghe", "Give one's attention to a sound.", "Listen to the audio clip and repeat each sentence.", "Hãy nghe đoạn âm thanh và lặp lại từng câu nhé.", "A1"),
    ("question", "/ˈkwestʃən/", "noun", "câu hỏi, thắc mắc", "A sentence worded or expressed so as to elicit information.", "Feel free to ask any question if something is unclear.", "Đừng ngại đặt bất kỳ câu hỏi nào nếu có điều gì chưa rõ ràng.", "A1"),
    ("answer", "/ˈænsər/", "noun", "câu trả lời", "A thing said, written, or done to deal with a question.", "She gave a precise and thoughtful answer.", "Cô ấy đã đưa ra một câu trả lời chính xác và sâu sắc.", "A1"),
    ("practice", "/ˈpræktɪs/", "noun", "sự luyện tập, thực hành", "Repeated exercise in or performance of an activity to acquire skill.", "Practice makes perfect; keep going every day!", "Luyện tập tạo nên sự hoàn hảo; hãy tiếp tục mỗi ngày nhé!", "A1"),
    ("mistake", "/mɪˈsteɪk/", "noun", "sai lầm, lỗi", "An action or judgment that is misguided or wrong.", "Making mistakes is a normal part of the learning curve.", "Mắc lỗi là một phần hoàn toàn bình thường trong quá trình học tập.", "A1"),
    ("sound", "/saʊnd/", "noun", "âm thanh, tiếng", "Vibrations that travel through the air and can be heard.", "Each phonetic symbol represents a unique English sound.", "Mỗi ký hiệu ngữ âm đại diện cho một âm thanh tiếng Anh độc đáo.", "A1"),
    ("voice", "/vɔɪs/", "noun", "giọng nói", "The sound produced in a person's larynx and uttered through the mouth.", "Record your voice to check your pronunciation against the model.", "Hãy ghi âm giọng nói của bạn để so sánh phát âm với giọng mẫu.", "A1"),
]

def seed_dictionary():
    print("=" * 60, flush=True)
    print("Starting Optimized Dictionary Vocabulary Seeding into MySQL...", flush=True)
    print("=" * 60, flush=True)

    db = SessionLocal()
    inserted_count = 0
    skipped_count = 0

    try:
        # Tải trước toàn bộ từ hiện có vào bộ nhớ (chỉ 1 truy vấn duy nhất)
        existing_words = {r[0].strip().lower() for r in db.query(DictionaryWord.word).all() if r[0]}
        print(f"Loaded {len(existing_words)} existing words into memory.", flush=True)

        to_add = []

        # 1. Nạp từ danh sách COMMON_VOCABULARY
        print(f"[1/3] Processing {len(COMMON_VOCABULARY)} curated common words...", flush=True)
        for word, ipa, pos, mean_vi, def_en, ex_en, ex_vi, lvl in COMMON_VOCABULARY:
            clean_word = word.strip().lower()
            if clean_word in existing_words:
                skipped_count += 1
                continue

            dw = DictionaryWord(
                word=clean_word,
                ipa=ipa,
                part_of_speech=pos,
                meaning_vi=mean_vi,
                definition_en=def_en,
                example_sentence=ex_en,
                example_translation=ex_vi,
                level=lvl
            )
            to_add.append(dw)
            existing_words.add(clean_word)
            inserted_count += 1

        # 2. Nạp từ curriculum VOCABULARY (content_pack.py)
        print("[2/3] Processing curriculum vocabulary from content_pack.py...", flush=True)
        curriculum_count = 0
        for lesson_id, items in VOCABULARY.items():
            lvl = "A1" if lesson_id <= 4 else ("B1" if lesson_id <= 8 else "B2")
            for item in items:
                w_text = item[0].strip().lower()
                meaning_vi = item[1].strip()
                example_en = item[2].strip() if len(item) > 2 else ""

                if w_text in existing_words:
                    skipped_count += 1
                    continue

                dw = DictionaryWord(
                    word=w_text,
                    ipa="",
                    part_of_speech="phrase" if " " in w_text else "noun",
                    meaning_vi=meaning_vi,
                    definition_en=f"Curriculum vocabulary for lesson {lesson_id}.",
                    example_sentence=example_en,
                    example_translation="",
                    level=lvl
                )
                to_add.append(dw)
                existing_words.add(w_text)
                curriculum_count += 1

        inserted_count += curriculum_count

        # 3. Nạp từ bảng Flashcards hiện có nếu chưa có trong Dictionary
        print("[3/3] Syncing existing Flashcards into Dictionary...", flush=True)
        cards = db.query(Flashcard).all()
        flashcards_count = 0
        for card in cards:
            if not card.word:
                continue
            clean_w = card.word.strip().lower()
            if clean_w in existing_words:
                skipped_count += 1
                continue

            dw = DictionaryWord(
                word=clean_w,
                ipa=card.ipa or "",
                part_of_speech="noun",
                meaning_vi=card.meaning or "Từ vựng flashcard",
                definition_en=card.hint_example or "",
                example_sentence=card.hint_example or "",
                example_translation="",
                audio_url=card.audio_url,
                level="A2"
            )
            to_add.append(dw)
            existing_words.add(clean_w)
            flashcards_count += 1

        inserted_count += flashcards_count

        print(f"Saving {len(to_add)} words to database in single batch...", flush=True)
        db.add_all(to_add)
        db.commit()

        total_words = db.query(DictionaryWord).count()
        print("\n" + "=" * 60, flush=True)
        print(f"[SUCCESS] Dictionary Seeding Complete!", flush=True)
        print(f"  - Newly inserted: {len(to_add)} words", flush=True)
        print(f"  - Already existed: {skipped_count} words", flush=True)
        print(f"  - Total words now in database: {total_words} words", flush=True)
        print("=" * 60, flush=True)

    except Exception as e:
        db.rollback()
        print(f"[ERROR] Seeding failed: {e}", file=sys.stderr, flush=True)
        raise e
    finally:
        db.close()

if __name__ == "__main__":
    seed_dictionary()
